# Documenting Limitations of Scaled-Down Environments Relative to Target Systems

## Objectives

Reliability testing is often conducted in an environment smaller than the target system to reduce costs, control risks, and enable repeatable experiments. A scaled-down environment may contain only a fraction of instances, data volume, traffic, deployment zones, or dependencies. This helps verify logic and certain failure behaviors, but results do not automatically represent the production system.

A test can pass in staging yet fail in live deployment due to higher concurrent connections, different data distributions, higher network latency, increased replica lag, skewed queue partitions, or a shared failure domain being impacted. If reports omit these differences, readers may extrapolate results beyond the evidence.

This lesson belongs to the **Environment and Data** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It guides how to:

- Compare a scaled-down environment against the target system across architecture, resource, data, load, and operational dimensions.
- Record differences, assumptions, and limitations of each test.
- Distinguish what can be concluded, what serves only as a reference signal, and what remains unverified.
- Avoid invalid linear extrapolation from small environments to large systems.
- Design compensating tests or alternative evidence for limitations that cannot be reproduced.
- Link environment limitations to SLIs/SLOs, fault injection, failover, RTO/RPO, and residual risks.

## 1. Why a Scaled-Down Environment Does Not Fully Represent the Target System

A scaled-down environment typically preserves part of the target system's architecture or functionality while reducing scale to fit testing capacity. For example:

- Target system runs 30 application instances; test environment has only 3.
- Production deploys across 3 availability zones; staging has only 1 zone.
- Target database holds terabytes of data; test dataset has only tens of gigabytes.
- Target system handles thousands of concurrent connections; test environment generates a few hundred.
- Production uses real external services; staging substitutes mocks.
- Target system serves many tenants with skewed load distribution; test environment uses a single synthetic tenant.

These changes can affect results nonlinearly. Increasing instance counts does not necessarily scale throughput proportionally because contention can emerge at the database, locks, network, or shared dependencies. Reducing partition counts can alter message distribution and rebalance behavior. Small datasets may fit entirely in cache, whereas production routinely reads cold data from storage.

Distinguish three types of representativeness:

- **Functional representativeness:** components and business flows under test exist and behave similarly.
- **Configuration representativeness:** versions, parameters, limits, and orchestration mechanisms match the target system.
- **Scale and behavioral representativeness:** load, data, concurrency, topology, and failure domains are close enough for results to apply to the question under study.

An environment may have strong functional representativeness yet poor scale representativeness. For example, staging may have enough APIs, databases, and queues to test idempotency, but lack enough partitions or volume to conclude maximum production throughput.

Therefore, never attach a vague label like "staging matches production." State explicitly along which dimensions they match, where they differ, and how those differences limit conclusions.

## 2. Building a Comparison Table Between Test Environment and Target System

Before designing tests, construct a table comparing attributes that could affect outcomes. Use actual metrics or configurations where available; if unknown, mark explicitly as unverified.

| Comparison Dimension | Target System | Scaled-Down Environment | Impact to Evaluate |
|---|---|---|---|
| Instance count | E.g., 30 | E.g., 3 | Capacity, load balancing, node loss |
| Failure domains | 3 zones, multiple racks | 1 zone | Cannot prove zone-failure tolerance |
| CPU and memory | Large instances, dedicated limits | Smaller instances | Throughput, GC, saturation |
| Database | Multi-node, large data | One primary and one small replica | Locks, I/O, replication lag |
| Queue/broker | Many brokers and partitions | Few brokers/partitions | Fan-out, rebalance, throughput |
| Network | Multi-region, multiple hops | Single internal network | RTT, packet loss, DNS, and routing |
| Dataset | Large data, realistic skew | Small synthetic dataset | Cache hits, indexes, query plans |
| Workload | Many tenants, bursts, peak hours | Fixed load | Concurrency, fairness, autoscaling |
| External dependencies | Real providers | Mocks or sandboxes | Latency, rate limits, error semantics |
| Observability | Production telemetry pipeline | Test pipeline | Sampling, retention, completeness |
| Operations | On-call, runbooks, automation | Manual actions | Detection, response, and recovery time |

The comparison table must be backed by evidence sources: deployment manifests, runtime configurations, aggregated workload statistics, topology descriptions, operational metrics, or exercise results. Do not fill in estimates as if they were verified configurations.

### Classifying Differences

Differences can be classified by impact severity:

- **Does not affect the test question:** difference exists but does not influence measured behavior. State the rationale.
- **Controllable:** difference can be compensated via configuration, workload, or separate checks.
- **Limits conclusions:** difference restricts results strictly to the scaled-down environment.
- **Blocks test:** missing essential components or conditions prevents answering the question.

For example, a test checking how an API classifies malformed responses may not need all 30 instances. However, a test verifying survival of an availability zone loss cannot draw conclusions from a single-zone environment.

## 3. Comparing Architecture and Topology

Topology directly governs request paths, blast radius, and redundancy mechanisms. Document the following differences:

- Instance counts and placement distribution.
- Number of zones, regions, racks, or failure domains.
- Number of database nodes, replicas, and primary election mechanisms.
- Number of brokers, partitions, consumer groups, and workers.
- Load balancers, ingress, service mesh, and DNS.
- Network paths between internal components and external dependencies.
- Storage of sessions, caches, and shared state.
- Autoscaling mechanisms and scale-in/scale-out conditions.

### Impact of Reducing Node Count

When production has many nodes while the test environment has only one or two, certain behaviors cannot be fully reproduced:

- Losing one node can eliminate total capacity rather than only a fraction.
- Too few nodes exist to test quorum or leader election as in production.
- Partition rebalancing may not occur or may behave differently.
- Load balancers have fewer targets and distribute traffic differently.
- Nodes may reside on the same host or zone, creating common-mode failures.
- Remaining nodes may lack capacity to absorb load after failover.

For example, production has 6 workers, each handling 100 tasks/second. Staging has 2 workers, each handling 100 tasks/second. Stopping one worker in staging loses 50% of capacity, whereas stopping one worker in production loses roughly 16.7% of capacity if load is evenly distributed and remaining workers have sufficient headroom. The two tests cannot be interpreted identically.

### Impact of Failure Domains

If production spans three zones while staging runs in one zone, staging can test process failure or instance failure, but cannot prove tolerance of zone loss. Simulating stopping a pod is not equivalent to losing an entire zone's network, storage, and control plane.

Reports must record the exact layer at which faults were injected:

- Process termination.
- Container or virtual machine termination.
- Disconnecting a subnet.
- Losing a zone.
- Losing a region.
- Losing control plane or shared services.

Do not use fault results from a lower layer to claim verification of a higher-layer fault.

## 4. Comparing Resources and Processing Capacity

Smaller environments typically have lower CPU, memory, storage, and network resources. This affects not only throughput but also how the system surfaces failures.

### CPU and Memory

Small CPU quotas can trigger throttling differently from production. Fewer cores alter concurrency, scheduling, and garbage collection. Smaller heaps can trigger more frequent GC; larger heaps hold more data and increase collection pause times.

When comparing, record:

- Core counts and actual CPU quotas.
- CPU requests/limits and throttling levels.
- RAM, heap, native memory, and container limits.
- Runtime, JVM or other runtime version, and GC settings.
- Thread counts, workers, and connection pools.
- CPU/memory utilization before, during, and after workloads.

Do not compare CPU percentages alone. 70% of 2 vCPUs differs from 70% of 32 vCPUs in absolute capacity. Likewise, adding CPU does not always resolve bottlenecks if the system is waiting on I/O or locks.

### Storage and I/O

Smaller storage may differ from production in device type, IOPS, throughput, and latency. Small datasets can fit in the OS page cache, whereas production reads from disk. Test databases may not face the same contention or checkpoint pressure as large systems.

Record:

- Storage type and IOPS/throughput limits.
- Capacity and utilization levels.
- Read/write latency and queue depth.
- Dataset, index, and transaction log sizes.
- Backup, compaction, vacuum, or checkpoint behavior.
- How storage is shared across instances.

### Network

Network latency and bandwidth affect request fan-out, replication, quorum, and timeouts. A co-located single-host environment can have very low RTT that cannot represent cross-region calls.

Record:

- RTT between components.
- Bandwidth and egress/ingress limits.
- Packet loss, retransmissions, and connection resets.
- DNS lookup and connection setup times.
- Network policies, proxies, service mesh, and TLS overhead.
- How latency or packet loss is simulated if real topology is absent.

If the network path cannot be reproduced, controlled delay can be added to test a specific hypothesis. However, latency injection does not simulate every property of an inter-region network, such as routing convergence, DNS failover, congestion, or control-plane failures.

## 5. Documenting Workload and Concurrency Limitations

Load in a scaled-down environment is often constrained by generators, client counts, network, or infrastructure capacity. Record both planned load and actual achieved load.

Key attributes:

- Requests/second and tasks/second.
- Session counts and concurrent connections.
- Read/write ratios and endpoint distribution.
- Payload sizes and data distribution.
- Bursts, spikes, ramp-up, and ramp-down.
- Think time or intervals between user actions.
- Tenant counts, skew across tenants, and partitions.
- Retries generated by clients or services.
- Background load from backups, batches, and scheduled jobs.

### Why Lowering Concurrency Changes Behavior

Concurrency affects contention, locks, connection pools, queues, and schedulers. A test matching production throughput at lower concurrency may not produce the same resource contention.

For example, 1,000 requests/second can come from 100 continuous clients or from 10,000 users with varying think times. Both workloads share the same throughput yet differ in open connections, bursts, wait times, and connection pool pressure.

### Generators Are Also a Limitation

If a load generator lacks sufficient CPU or network, it can become the bottleneck. Observed throughput then reflects generator capacity rather than target system capacity.

Measure:

- Generator CPU, memory, and network usage.
- Requests scheduled, sent, and acknowledged.
- Generator-side wait queues.
- Connection reuse and socket limits.
- Generator-induced errors.
- Discrepancy between target load and actual load.

If the generator fails to achieve target load, the test cannot conclude the system handles that load level. Reports must record actual achieved load and reasons for discrepancies.

## 6. Comparing Test Data with Target Data

Data size is not the sole factor. Distribution, skew, freshness, access patterns, and inter-table relationships can alter query plans, cache hit ratios, locks, and replication.

### Data Attributes to Record

| Attribute | Examples to Record | Potential Impact |
|---|---|---|
| Total size | GB/TB, record counts | Indexes, storage, and scans |
| Size distribution | Small/large records, long payloads | Memory, network, and serialization |
| Skew | One tenant or partition drives most traffic | Hot keys, locks, and hotspots |
| Cardinality | Distinct values in fields | Indexes and query selectivity |
| Relationships | Child records per parent record | Joins and cascades |
| Data age | Fresh, old, historical | Caches, partitions, and retention |
| Read/write ratio | Reads, inserts, updates, deletes | Locks, logs, and replication |
| Consistency | State across origin and replicas | Stale reads and reconciliation |
| Access patterns | Hot set, cold set, sequential/random access | Cache hits and I/O |

Small datasets may reside completely in RAM, yielding markedly lower latency and higher throughput than production. Conversely, synthetic datasets with unrealistic distributions may create worse hotspots than production.

### Synthetic and Anonymized Data

When production data cannot be used, generate synthetic data or use policy-compliant anonymized data. Preserve properties vital to the test question:

- Record size distribution.
- Skew across tenants or keys.
- Correlations between fields.
- Status ratios and transaction history.
- Counts of related records.
- Update frequency and access intensity.
- Validity of business invariants.

Do not copy sensitive data into test environments merely to make datasets larger. If synthetic data cannot preserve a required property, document the limitation and design specialized checks.

### Checking Cache Effects

Repeated tests against the same dataset gradually warm caches. Without distinguishing cold-cache and warm-cache states, results across runs are not directly comparable.

Design separately for:

- Cold start: starting with empty caches or a defined cache state.
- Warm steady state: workload long enough for caches to reach representative levels.
- Cache eviction: pressure shifting the hot data working set.
- Cache dependency failure: testing fallbacks and load shifting to the database.

Document how caches are preserved, flushed, or warmed before each run.

## 7. Documenting Dependency and External Service Limitations

A test environment may replace real dependencies with mocks, stubs, or sandboxes. This aids fault control and experiment repeatability, but verifies only the behaviors modeled by the replacement.

### Mocks, Stubs, and Sandboxes

- **Stub:** returns pre-defined responses to support a specific flow.
- **Mock:** simulates behavior and can assert expected interactions.
- **Sandbox:** provider-offered test environment with semantics closer to the real service, though still differing in capacity, data, and operations.
- **Real service:** dependency used in the target environment, subject to real rate limits, outages, and provider changes.

If a mock returns responses instantaneously, it fails to test latency, connection timeouts, retries, rate limits, or ambiguous transaction states. If a sandbox uses tiny data and low load, it likewise does not prove capacity of the real provider.

### Dependency Matrix

| Dependency | Usage in Test Environment | Differences to Record | Compensating Evidence |
|---|---|---|---|
| Payment provider | Mock | Does not reflect real rate limits and transaction processing | Sandbox exercises or API contract verification |
| Email/SMS | Stub | Does not measure end-to-end delivery latency | Provider metrics/receipts in separate tests |
| Identity provider | Sandbox | Tenant and load differ from production | Token expiry, rate limit, and failover tests |
| Database | Smaller instance | Different capacity, IOPS, and replicas | Query benchmarks and replication checks |
| Message broker | Fewer brokers/partitions | Different rebalancing and quorum | Target-topology testing or separate exercises |

When an external dependency lies on a user journey's SLI path, do not exclude its errors from results solely because tests used a mock. State explicitly that the real dependency was not verified and avoid conclusions beyond the tested model.

## 8. Limitations When Testing Failover and Fault Tolerance

Failover depends on topology, failure domains, failure detection mechanisms, write authority, replica data, and remaining capacity. Scaled-down environments often fail to reproduce all these factors.

### What May Be Missing

- Insufficient nodes to test quorum or elections.
- Lacking multiple independent zones or regions.
- Standbys not running under realistic load.
- Replica lag differing from production due to lower write rates.
- Absence of realistic network partitions.
- Different control plane and DNS characteristics.
- Insufficient traffic to check post-failover distribution.
- Absence of concurrent writes or long-running transactions.
- No failback or reverse synchronization testing.

For example, if staging has one primary and one small replica in the same zone, promoting the replica proves role switching within that environment. It does not prove survival of a zone outage or region outage.

### Stating Fault Scope Explicitly

Reports must distinguish:

- Process crash.
- Instance/VM failure.
- Host failure.
- Zone outage.
- Region outage.
- Network partition.
- External dependency unavailability.
- Control plane failure.

Each level has a different blast radius and recovery mechanism. Do not call every test that stops one pod a "disaster recovery test."

### RTO/RPO Limitations

RTO measures time to restore defined functionality; RPO measures maximum acceptable data loss. Results in a scaled-down environment apply strictly to the tested configuration, load, and data.

If staging has less data, lower replication lag, or fewer active transactions, observed RPO may look better than production. If only one user checks after failover, RTO may not reflect recovery time when real traffic returns.

Record:

- Start and end timestamps of RTO measurement.
- Business functions used for verification.
- Load and concurrency at failover time.
- Data volume and write rate.
- Pre-incident replica lag.
- Confirmed transactions and reconciliation outcomes.
- Which parts were simulated or untested.

## 9. Extrapolating Results: What Can and Cannot Be Inferred

Extrapolation uses results at one scale or condition to estimate behavior at another scale. Do this cautiously because many system properties do not scale linearly.

### Cases Where Simple Estimation May Apply

If a component is independent, contention-free, and shares no dependencies, throughput may scale roughly proportionally with instance count over a bounded load range. Even then, this assumption must be verified—never treated as a universal rule.

For example, 2 instances handling 200 requests/second does not prove 20 instances handle 2,000 requests/second. As scale rises, databases, networks, caches, locks, queues, or load balancers can become bottlenecks.

### Why Extrapolation Fails

- Contention grows when multiple workers update shared data.
- Connection pools or databases do not scale alongside instance counts.
- Hot keys or tenant skew concentrate load.
- Network hops and cross-zone traffic increase.
- Cache hit ratios shift with working set size.
- Queue partitions are insufficient to spread load across consumers.
- Autoscaling incurs detection and startup delays.
- External dependency rate limits hit caps.
- Failure domains and common-mode faults change with topology.

### How to Report Extrapolations

If providing estimates, state explicitly:

1. Initial measured data and tested scale.
2. Scaling and independence assumptions.
3. Model or formula used.
4. Unverified bottlenecks.
5. Uncertainty intervals or applicability bounds.
6. Additional tests needed for confirmation.

Present estimates as hypotheses or conditional projections, not direct measurements. If no basis exists for extrapolation, state clearly that conclusions cannot yet be drawn.

## 10. Designing Compensating Evidence for Environment Limitations

Not every difference can be recreated in staging. Multiple evidence sources can be combined to narrow gaps, while keeping a strict boundary between direct measurements and indirect evidence.

### Supplementary Evidence Sources

- **Aggregated production telemetry:** workload, latency, error ratios, queue age, saturation, and data distribution.
- **Component benchmarks:** measuring databases, storage, networks, or runtimes at larger scale.
- **Contract tests:** verifying request/response and semantics with dependencies.
- **Sandbox tests:** verifying provider integration within sandbox bounds.
- **Operational exercises:** testing runbooks, access permissions, alerts, and cutover procedures.
- **Fault simulation:** injecting controlled latency, packet loss, timeouts, or error responses.
- **Architectural analysis:** assessing failure domains, capacity, quorum, and common-mode failures.
- **Canary or phased rollouts:** gathering narrow-scope evidence during controlled, approved deployments.

Supplementary evidence does not automatically replace missing tests. For example, production telemetry shows the system once handled a certain load, but does not prove region-outage behavior. A database benchmark does not prove the full order-placement journey meets SLOs.

### Limitations and Compensating Evidence Matrix

| Environment Limitation | What Cannot Be Concluded | Supplementary Evidence or Test |
|---|---|---|
| Single zone only | Zone-failure tolerance | Multi-zone exercise in an appropriate environment |
| Small dataset | Production-scale queries and I/O | Benchmarks with representative dataset and workload stats |
| Few brokers/partitions | Target-topology rebalancing and throughput | Scaled-topology test or broker benchmark |
| Mock dependency | Real latency, rate limits, and semantics | Sandbox/contract tests and provider verification |
| Weak generator | Maximum service capacity | Distributed generators or runs on adequately sized infra |
| No concurrent write load | Contention and replication under load | Concurrent-write tests and failover while writing |
| No failback | Safety of returning to primary | Reconciled failback exercise |

Every piece of evidence needs a source, execution date, version, and scope. Do not blend old production data with current staging without noting version or configuration differences.

## 11. Linking Environment Limitations to SLIs/SLOs

SLIs measure a service property; SLOs set targets within a defined scope and window. When environments are scaled down, evaluate whether measurements preserve SLI meaning.

Examples:

- Success ratio may remain useful if request definitions and business logic match.
- p95 latency may be unrepresentative if networks, CPU, or datasets differ significantly.
- Maximum throughput cannot be extrapolated if generators or dependencies bottleneck.
- Queue age may be meaningful if enqueue and completion rates are modeled properly.
- RTO/RPO cannot be generalized if topology, data, and write load differ from the target system.

### SLI Applicability Assessment Table

| SLI | Conditions for Meaningfulness | Limitations to Document |
|---|---|---|
| Request success ratio | Same contracts, logic, and classification rules | Workload and dependencies differ |
| p95/p99 latency | Equivalent or calibrated network paths, resources, and data | Small environments may show artificially low latency |
| Throughput | Generators, downstreams, and resources are not artificial bottlenecks | Do not extrapolate without testing scaling |
| Task completion | Equivalent queues, workers, and deadlines | Fewer partitions can alter scheduling |
| Data consistency | Same write/read semantics and replication | Small datasets do not reflect lag under load |
| Failover duration | Equivalent topology and failure domains | Testing only process failure does not prove zone failure |
| RTO/RPO | Same data scope, load, and measurement markers | Fewer transactions and low replica lag yield optimistic results |

SLO conclusions must distinguish:
- Measured and met in the scaled-down environment.
- Measured and missed.
- Unmeasured due to missing conditions.
- Supported by indirect evidence but not directly verified.
- Concludable only within a specific scope.

Do not state "production SLO met" based solely on staging results without proving representativeness.

## 12. Managing Assumptions, Residual Risks, and Release Decisions

Environment limitations create residual risk. Every major limitation should become an action item with an owner and next step.

Example:

| ID | Limitation/Risk | Impact on Conclusion | Action |
|---|---|---|---|
| ENV-01 | Staging has only one zone | Zone-loss tolerance unproved | Schedule multi-zone exercise |
| ENV-02 | Dataset much smaller than production | Large-scale query plans and storage I/O unverified | Build representative dataset or dedicated benchmark |
| ENV-03 | Payment uses a mock | Real timeouts, rate limits, and transaction states unverified | Run contract/sandbox tests |
| ENV-04 | Load generator below target load | Cannot conclude capacity at required load | Scale generator and rerun |
| ENV-05 | No failback in test | Safe return to primary unverified | Design failback exercise |

Each item should record:

- Differing conditions and evidence.
- Affected requirements or SLIs.
- Likelihood and impact.
- Confidence level of current conclusions.
- Responsible owner.
- Next action and due date.
- Criteria to close or obtain authorized risk acceptance.

### Release Decisions

Scaled-down environment results can support release decisions when scope is understood and residual risks remain within owner-accepted bounds. However, decision-makers must know which parts were directly verified, which rely on other evidence, and which lack evidence.

Never use a single PASS result to mask topology, data, or workload differences. Reports should state conclusions per requirement and per limitation.

## 13. Practical Example: Staging Smaller Than Production

Suppose the target system has:

- 24 application instances distributed across 3 zones.
- Primary database and 3 replicas.
- 12 broker nodes with many partitions.
- 2 TB dataset.
- Peak workload of 2,000 requests/second.
- Many tenants with uneven access patterns.
- Real payment provider and external notification provider.

The staging environment has:

- 4 application instances in one zone.
- One database primary and one small replica.
- 3 broker nodes with fewer partitions.
- 80 GB synthetically generated dataset.
- Load generator capping at 500 requests/second.
- Mocked payment and notification providers.

### Test Results

Suppose the staging test achieves:

- 99.95% success ratio at 500 requests/second.
- 350 ms p95 latency.
- Stopping one application instance keeps the system serving requests.
- Queue backlog clears completely after fault removal.
- Zero duplicate transactions detected in the test dataset.

### Supportable Conclusions

- Request-handling logic and partial traffic shifting upon losing one application instance were verified in staging.
- At 500 requests/second with the tested dataset, measured SLIs met test thresholds.
- Under the executed queue and worker scenario, backlogs drained after fault removal.
- Idempotency was verified under the simulated retry and redelivery cases.

### Unsupportable Conclusions

- Capacity at 2,000 requests/second is unproved because the generator reached only 500.
- Zone-loss tolerance is unproved because staging has only one zone.
- Database replication and failover under production topology are unverified.
- Broker rebalancing and quorum at target node/partition counts are unverified.
- Queries and I/O over a 2 TB dataset are unevaluated.
- Real payment provider rate limits, latency, and ambiguous transaction states are unproved.
- Production RTO/RPO cannot be proved from staging failover results.

This reporting style preserves the test's value without exaggerating outcomes. Gaps feed directly into benchmarks, sandbox tests, multi-zone exercises, and pre-release checks.

## 14. Template for Documenting Environment Limitations in Test Reports

Use the following structure to document each limitation:

~~~text
Environment ID:
Target system:
Test objective:
Tested configuration:
Target configuration:
Observed difference:
Evidence/source:
Affected requirement or SLI:
Potential impact:
Conclusion supported by this test:
Conclusion not supported:
Compensating evidence:
Residual risk:
Owner and next action:
Review date:
~~~

Example:

~~~text
Environment ID: reliability-staging-03
Test objective: verify application failover when losing one instance
Tested configuration: 4 instances, 1 zone, 80 GB dataset
Target configuration: 24 instances, 3 zones, 2 TB dataset
Observed difference: missing second and third zones in staging
Evidence/source: deployment manifest and topology inventory
Affected requirement: service continuity during zone loss
Potential impact: cannot evaluate zone-level correlated failures
Conclusion supported: traffic shifts when one application instance stops
Conclusion not supported: system survives loss of an entire zone
Compensating evidence: none yet
Residual risk: zone-loss recovery remains unverified
Owner and next action: SRE to schedule multi-zone exercise
Review date: prior to production approval
~~~

Do not fill in speculative details. If a field lacks data, write "unverified" and specify who must provide the evidence.

## 15. Common Mistakes

**Calling staging a production replica without a comparison table.** Environment names do not prove equivalent topology, data, or configuration.

**Extrapolating throughput linearly.** More instances do not guarantee proportional capacity when databases, networks, or shared dependencies bottleneck.

**Comparing CPU percentages alone.** The same percentage on different hardware does not mean equal absolute capacity. Record cores, quotas, and throttling.

**Using small datasets and concluding production queries are fast.** Small data may stay cached and fail to produce the same query plans or I/O.

**Using mocks to conclude real dependencies are reliable.** Mocks verify only programmed behavior. Sandboxes or separate checks are needed for external semantics.

**Stopping one pod and claiming disaster recovery was tested.** Process failure, instance failure, zone outage, and region outage are distinct failure domains.

**Ignoring load generator limits.** If the generator fails to reach target load, results do not prove system capacity at that level.

**Mixing direct measurements and indirect evidence.** Reports must record the source, date, version, and scope of every source.

**Excluding limitations from release decisions.** Gaps in RTO/RPO, data, or dependencies can outweigh a passing staging test.

**Failing to update limitations when environments change.** Environments may scale up or swap dependencies. Comparison tables and conclusions must match the exact configuration version of the run.

## 16. Checklist for Documenting Scaled-Down Environment Limitations

- [ ] Target system and tested environment are clearly identified.
- [ ] Topology, node counts, failure domains, and dependencies are compared.
- [ ] CPU, memory, storage, network, and resource limits are documented.
- [ ] Data volume, distribution, skew, age, and access patterns are recorded.
- [ ] Target workload and actual achieved load are documented.
- [ ] Load generator verified not to be a bottleneck.
- [ ] Real dependencies, sandboxes, mocks, and stubs are distinguished.
- [ ] Faults that can and cannot be reproduced in the test environment are identified.
- [ ] Limits on failover, failback, replication, RTO, and RPO are clearly stated.
- [ ] Direct measurements are separated from estimates and indirect evidence.
- [ ] No linear extrapolation without verifying scaling assumptions.
- [ ] Each critical limitation identifies affected requirements/SLIs and residual risk.
- [ ] Supplementary evidence or test plans exist to close gaps.
- [ ] Report conclusions stay strictly within what data supports.

Documenting limitations of scaled-down environments helps readers understand precisely what tests proved and what they did not. When differences in topology, resources, workload, data, and dependencies are stated transparently, SLI/SLO and fault-injection results can be applied within their valid scope, while key gaps turn into concrete verification plans before operational or release decisions.
