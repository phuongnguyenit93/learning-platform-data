# Reconciling Verified Capacity Against Cost and Service Objectives

A server cluster can achieve impressive throughput in a microbenchmark and still fail production capacity needs. Benchmarks may run on tiny datasets, hit a single endpoint, skip database round-trips, or ignore peak loads. Conversely, a system may be heavily over-provisioned to hit SLOs while costs balloon from idle instances, oversized databases, or unoptimized network transfers.

Capacity assessment must connect three questions: how much load the system has proven it can handle under realistic conditions; how well that capacity satisfies service objectives and demand forecasts; and how much the organization pays to sustain that capacity and reliability.

**Verified capacity** is the load a service has proven it can sustain stably under defined conditions, configuration, and test durations while meeting targets for latency, error rate, data integrity, and recoverability. **Reconciling cost and service objectives** means comparing verified capacity against demand forecasts, SLIs/SLOs, recovery targets, and total cost to choose a cost-effective configuration within accepted risk bounds.

In the DevOps Reliability Operations module, this reconciliation serves as key evidence in the Operational Readiness Review (ORR). The ORR must confirm the service has enough capacity for expected load, keeps headroom for growth or partial infrastructure loss, meets quality targets, and has well-understood costs. No isolated throughput figure can substitute for this evaluation.

## 1. How Does Verified Capacity Differ from Nominal Capacity?

Nominal capacity is typically inferred from vendor specs, CPU/memory counts, max connection settings, or isolated benchmarks. It helps formulate an initial hypothesis, yet it does not prove the live service can serve users at that level.

Verified capacity must tie to a specific workload, configuration, and pass criteria. Claiming an API handles 2,000 requests per second means little without knowing:

- What payload sizes and business distribution requests carry?
- What read/write ratios, cache hits, database queries, and dependency calls occur?
- Whether p95 and p99 latencies stay inside SLOs?
- What error, timeout, retry, and rejection rates occur?
- Whether CPU, memory, connection pools, queues, and storage keep headroom?
- How long the system sustained that load?
- Whether targets still hold when an instance or zone fails?
- Whether data processes accurately without dropped or duplicated transactions?

### Capacity Must Be Tied to Test Conditions

A capacity test report should record:

| Attribute | Information to Store |
|---|---|
| Version | Build, commit, container image, and dependency versions |
| Configuration | Instance counts, CPU, memory, autoscaling, pools, caches, and database tier |
| Environment | Production parity, zones, networking, and quotas |
| Workload | Request mix, payload sizes, datasets, tenants, read/write ratios, and concurrency |
| Load | Arrival rate, target throughput, ramp-up, bursts, and hold duration |
| Dependencies | Databases, queues, identity, external providers, and related caps |
| Quality | Latency percentiles, error rates, availability, and business outcomes |
| Resources | CPU, memory, I/O, connections, queue depth, network, and storage |
| Simulated faults | Lost instances, zones, dependencies, or injected latency |
| Conclusions | Achieved load, limiting conditions, bottlenecks, and untested scope |

If production configuration differs from test configuration, explain the differences and assess their impact. Never present results from a smaller environment or a different database tier as verified production capacity.

### Defining Sustainable Load

**Sustainable capacity** is the load level a system maintains over a sufficiently long duration while meeting quality and operational targets. It differs from peak throughput glimpsed for a few seconds.

As load climbs, throughput initially scales nearly linearly. Once a resource saturates, latency climbs sharply, queues lengthen, and error rates rise. The highest load before violating service criteria provides a far more realistic basis for capacity planning.

A capacity result should state at minimum:

- Load sustained continuously over the test duration.
- Load level where latency or error rates begin breaching thresholds.
- Which resource or dependency became the bottleneck.
- Behavior as load drops after an overload phase.
- Sustainable load when partial capacity is lost.
- Conditions required for the result to hold—such as warm caches, replica counts, or quotas.

## 2. Starting from Service Objectives and Load Demand

Required capacity cannot be decided purely from hardware specs. First define what the service must deliver, what quality users expect, and how demand varies.

### Translating Expectations into SLIs and SLOs

SLIs measure an aspect of service quality; SLOs set targets for SLIs over a time window. Capacity-relevant indicators typically include:

- **Latency:** time users wait for an operation to finish.
- **Throughput:** requests, transactions, or tasks completed per unit time.
- **Error rate:** fraction of failed operations per agreed definitions.
- **Availability:** fraction of time or requests meeting readiness criteria.
- **Freshness:** data recency where services deliver updated state.
- **Queue age:** age of pending work, especially in asynchronous flows.

For example, an order API SLO might require 99.9% of valid requests to succeed over a monthly window with p95 latency at or below 300 ms during peak hours. This is illustrative; real targets must come from business needs and user commitments.

SLOs require unambiguous measurement definitions. Counting HTTP `200` responses without verifying orders persisted durably makes metrics look green even as transactions vanish. Measuring latency solely inside app containers while ignoring gateways or clients can miss real user wait times.

### Distinguishing Quality Objectives from Capacity Limits

SLOs describe required quality. Capacity limits describe verified load bounds under defined conditions. They are related but distinct.

An API with a 300 ms p95 SLO might pass at 500 requests/second. At 800 requests/second, p95 jumps to 450 ms even before the system crashes. The system is still running yet already failing its SLO. Capacity planning must identify maximum load that still meets quality targets—not wait for 100% CPU or total request failure.

### Forecasting Workloads

Analyze multiple load patterns:

| Load Type | Characteristics | Questions to Answer |
|---|---|---|
| Normal | Typical day-to-day usage | What are baseline costs and standing capacity? |
| Periodic peak | Hourly, daily, seasonal, or business-cycle peaks | Does capacity cover those windows? |
| Burst | Sharp short-term surges | Can queues, autoscaling, and rate limits absorb them? |
| Growth | Monthly/quarterly growth in users, transactions, or data | When must resources expand? |
| Mix shift | Rising share of heavy operations, writes, or reports | Does the new workload shift bottlenecks? |
| Extraordinary events | Campaigns, reconciliations, imports, or dependency incidents | Is there a dedicated capacity plan for these events? |
| N-1 / degraded | Losing an instance, node, or zone | Does surviving capacity serve essential load? |

Base forecasts on historical data, business plans, event calendars, and owner-validated assumptions. For new services lacking history, use comparable workloads, user estimates, and safety margins; flag assumptions for updating once production telemetry arrives.

## 3. Determining Capacity from Test Results

A load testing program should map both the stable operating zone and where service targets begin breaking.

### Capacity Test Types

| Test Type | Objective | Outcomes to Observe |
|---|---|---|
| Smoke test | Confirm environment and core flows work under light load | Successful requests, metrics and telemetry flowing |
| Load test | Evaluate expected load under normal conditions | Throughput, latency, error rates, and resource usage |
| Stress test | Push beyond expected load to find limits and overload behavior | Saturation point, errors, queues, and recoverability |
| Spike test | Induce rapid load jumps and drops | Autoscaling, queues, rate limits, and post-burst latency |
| Soak test | Sustain load over extended periods | Memory leaks, connection leaks, queue drift, and performance decay |
| Scalability test | Add resources to measure capacity scaling | Scale-out/scale-up efficiency and marginal cost |
| Failover / N-1 test | Lose partial capacity under load | Surviving capacity, failover time, and SLOs |
| Recovery test | Reduce load or restore dependencies post-overload | Queue draining, data integrity, retries, and time to baseline |

Load tests must use realistic request mixes. Testing only a cache-read endpoint yields high throughput without representing order creation involving database writes, inventory reservation, and payment confirmation.

### Controlled Load Ramping

A common pattern steps arrival rate upward, holding each plateau long enough for stabilization before stepping higher. At each step, collect:

- Offered load: generated requests.
- Accepted load: requests admitted by the system.
- Completed throughput: requests finished successfully or failed.
- Latency distribution: p50, p90, p95, p99, and contextual max.
- Error and timeout rates.
- Queue depth, queue age, and pending requests.
- CPU, memory, GC, disk I/O, network, and connection pools.
- Database query latency, lock waits, connections, and replication lag.
- Resource cost over time where measurable.

Separate offered load from completed throughput. When systems drop or reject requests, completed throughput lags offered load. Reporting only accepted requests without noting dropped traffic misleads reviewers.

### Identifying Saturation Points

Saturation occurs when adding load stops producing proportional throughput gains while latency, queues, or error rates climb steeply. Bottlenecks can sit in CPU, databases, locks, connection pools, storage, networks, quotas, or external dependencies.

100% CPU is not the sole indicator. An app at 30% CPU can saturate because threads wait on databases, connection pools fill, or concurrency hits caps. Diagnosis requires combining layered telemetry with end-to-end business traces.

### Stating Capacity Scope Explicitly

Conclusions should take a concrete form:

- Under config A and workload B, the system sustains C requests/second for D minutes.
- p95 and p99 latencies hold within stated bounds.
- Error rates and business success rates reach stated figures.
- Peak resource usage and which bottleneck surfaces first.
- Surviving capacity when losing an instance or zone.
- Conditions not yet tested or proven.

Never state "system handles load well" or "ready for production" without quantitative criteria and evidence.

## 4. Reconciling Capacity Against Forecast Load and Headroom

Once verified sustainable capacity is known, compare it against current demand, growth forecasts, and degradation scenarios.

### What Is Headroom?

Headroom is spare capacity relative to expected demand or operational thresholds. It absorbs variance, growth, and outages without breaking SLOs.

A straightforward calculation:

\[
\text{Headroom} =
\frac{\text{Verified Capacity} - \text{Forecast Peak Load}}
{\text{Forecast Peak Load}} \times 100\%
\]

For example, with verified capacity of 1,000 requests/second and forecast peak of 800 requests/second:

\[
\text{Headroom} = \frac{1000 - 800}{800} \times 100\% = 25\%
\]

This formula holds only when capacity and forecast share the same workload, units, and quality targets. If verified capacity tested simple reads while forecasts include heavy writes, direct comparison is invalid.

### Normal Headroom vs. Partial Infrastructure-Loss Headroom

For critical services, compute capacity under N-1 or single-zone loss. A cluster handling 1,000 requests/second across all zones might drop to 600 requests/second if one zone fails. Against a 700 requests/second peak forecast, normal state passes while failover capacity falls short.

Compare at minimum:

- Normal capacity vs. forecast peak.
- Capacity after losing an instance or node.
- Capacity after losing a zone if required by architecture.
- Capacity when a dependency slows or switches to degraded mode.
- Capacity during autoscaling lag before new instances become ready.
- Capacity during rolling deployments or maintenance tasks.

### Sizing Headroom by Criticality

No universal headroom percentage fits every service. Required margin depends on:

- Load volatility and predictability.
- Autoscaling or provisioning lead time.
- Service criticality and blast radius.
- SLOs, RTO/RPO, and N-1 requirements.
- Time needed to detect, decide, and scale.
- Quota caps or vendor provisioning rates.

Services with steady load and fast autoscaling need different reserves from services facing sharp bursts or slow vendor quota approvals. Document headroom alongside rationale and review triggers.

### Time-Based Forecasting

Capacity plans must pinpoint when forecast demand overtakes capacity. Use low, base, and high scenarios:

| Scenario | Assumptions | How to Use |
|---|---|---|
| Low | Slower growth, fewer major events | Determine minimum baseline resources |
| Base | Follows business plans and current trends | Regular budgeting and capacity planning |
| High | Rapid growth, major campaigns, or adverse variance | Set scaling triggers and contingency plans |

Forecasts must state data sources, time horizons, assumptions, and confidence. When actual growth outpaces the high scenario, owners must trigger a review rather than clinging to stale numbers.

## 5. Measuring Cost in the Same Units as Service Value

Total infrastructure bills alone do not reveal whether a service is cost-effective. Allocate costs by service, environment, workload, or business unit to enable fair comparisons.

### Cost Categories

| Cost Category | Components to Include |
|---|---|
| Compute | VMs, container nodes, CPU, memory, accelerators, and autoscaling headroom |
| Storage | Database storage, object storage, snapshots, backups, and IOPS |
| Network | Egress, inter-zone/inter-region traffic, load balancers, NAT, and CDNs |
| Managed services | Managed databases, caches, queues, search, identity, and observability |
| Licensing | Per-instance, core, user, request, or capacity fees |
| Resilience | Replicas, standby regions, backup retention, and DR capacity |
| Non-production | Dev, test, staging, performance test, and ephemeral environments |
| Operations | Monitoring, logging, on-call tooling, support plans, and operational labor |
| Migration / change | Data migrations, parallel runs, dual-writes, and cutover phases |

Classify costs into:

- **Fixed / baseline cost:** ongoing expense to keep the service running even at low load.
- **Variable cost:** scales with requests, transactions, data volume, or active usage.
- **Step cost:** jumps in discrete steps when adding nodes, tiers, or licenses.
- **One-time cost:** initial migration, setup, testing, or procurement.

DR and headroom costs are easily overlooked when pricing only steady-state configs. Multi-zone resilience must count standby resources, replication, and recovery testing.

### Choosing Suitable Unit Cost Metrics

Useful unit metrics:

- Cost per successful request.
- Cost per completed transaction or order.
- Cost per active user or tenant.
- Cost per 1,000 API calls.
- Cost per GB stored or transferred.
- Cost per completed batch, report, or job.
- Cost per unit of capacity sustained within SLO.

For example, cost per successful transaction:

\[
\text{Cost per successful transaction} =
\frac{\text{Total service cost in period}}
{\text{Successful transactions in period}}
\]

Use business-defined successful transactions. Dividing by raw requests including retries and errors makes unit costs look artificially low. For shared services, apply transparent cost-allocation rules to prevent double-counting or omissions.

### Unit Cost Calculation Example

Suppose over one month a service incurs 48,000 currency units in total infrastructure and platform costs while completing 16 million successful transactions:

\[
\text{Unit cost} = \frac{48,000}{16,000,000}
= 0.003 \text{ per transaction}
\]

Figures are illustrative. Real reports must specify currency, time window, included cost components, and shared-service allocation rules.

## 6. Comparing Cost Against SLOs and Proven Capacity

The cheapest configuration is rarely the most cost-effective. Cutting compute until latency breaks SLOs or transaction errors rise can raise cost per successful outcome through retries, customer support, and manual remediation.

Compare each option across at least four dimensions:

1. Verified capacity under a representative workload.
2. SLI/SLO compliance and headroom.
3. Resilience under relevant failure scenarios.
4. Total cost and cost per completed unit of value.

### Configuration Comparison Table

| Option | Verified Capacity | SLO | N-1 / Degraded Capacity | Forecast Period Cost | Assessment |
|---|---:|---|---:|---:|---|
| A – Baseline | Measured via load test | Met at forecast load | Meets or fails per test | Comparison baseline | Current option |
| B – Rightsized | Must re-measure after trimming | May shrink headroom | May fail N-1 | Lower | Pick only if all criteria still pass |
| C – Optimized | Measured after cache/query/concurrency tuning | Needs verification | Needs verification | Can drop while holding capacity | Prioritize evaluating with evidence |
| D – Resilient | Extra standby or replicas | May improve | Clearer N-1 margin | Higher | Suits high outage-impact services |

Never fill capacity figures or mark passes from theoretical configurations. Every option must be tested on its matching setup or backed by empirically calibrated models.

### Cost-Performance Curve

Adding resources typically boosts throughput up to a point, after which marginal gains shrink. Trimming resources lowers cost until latency and errors jump near saturation.

Options can be visualized in a cost-by-option chart:

~~~mermaid
xychart-beta
    title "Illustrative Cost and Capacity Relationship"
    x-axis ["A", "B", "C", "D"]
    y-axis "Relative Cost" 0 --> 100
    bar [55, 38, 45, 78]
~~~

This chart illustrates comparison formatting only. Real analyses must pair cost with SLOs, headroom, and N-1 capacity; two identically priced options can carry vastly different risk profiles.

### Optimizing Cost While Preserving SLOs

Prioritize eliminating waste without degrading quality:

- Optimize queries, indexes, and transactions to shorten connection hold times.
- Cache data matching freshness requirements.
- Trim request/response payloads and unnecessary transfers.
- Autoscale on appropriate signals with safe min capacity and lead-time awareness.
- Rightsize CPU/memory from measurements rather than permanent over-allocation.
- Isolate batch workloads from interactive traffic.
- Match storage tiers and retention to data policies.
- Cut duplicate logs, sample traces cleanly, and retain essential metrics.
- Optimize job schedules and shut down idle non-production resources.
- Evaluate managed service tiers on real throughput, latency, and failover behavior.

Never cut replicas, backups, monitoring, or reserve capacity merely because utilization looks low on quiet days. Those resources provide essential fault tolerance.

## 7. Pricing Headroom and Reliability

Headroom costs money, yet lacking headroom costs money too. Running near saturation turns small bursts into latency spikes, timeouts, retries, and SLO breaches—triggering lost revenue, refunds, support load, and manual recovery.

Compare:

- Cost of maintaining reserve capacity.
- Probability and business impact of overload events.
- Cost of breaching SLOs or SLAs.
- Lead time to provision capacity when load rises.
- Ability to shed load via rate limits, queues, or degraded modes.
- Cost of operating and testing fallback plans.

### Headroom Is Not Useless Idle Capacity

Capacity unused during normal operation often absorbs bursts, failovers, or short-term growth. Evaluate it against the scenarios it protects.

For example, a payment service required to keep running through a zone outage relies on spare normal-state capacity so surviving zones can absorb shifted traffic. Trimming per-zone replicas saves money yet breaks N-1 compliance.

### Cost of Autoscaling

Autoscaling trims costs during quiet windows, provided you account for:

- Signal detection and new instance creation time.
- Startup time, image pulls, warm-up, and cache priming.
- Regional/zonal quotas and available capacity.
- Burst cost during scale-out.
- Scale-in delays and risk of terminating active instances.
- Minimum replicas needed for baseline load and failover.
- Whether trigger metrics oscillate or fire too late.

Autoscaling does not replace capacity planning. When bursts outpace provisioning times, systems still require headroom or admission control.

### Evaluating Total Cost of Ownership (TCO)

When comparing architectures or providers, compute TCO over a consistent horizon:

\[
TCO = C_{\text{compute}} + C_{\text{storage}} +
C_{\text{network}} + C_{\text{license}} +
C_{\text{operations}} + C_{\text{resilience}}
\]

Include amortized setup or migration costs where relevant. Document which items are included and where data is missing. An option with a lower cloud bill that demands heavy manual toil or extra licenses may cost more over its full lifecycle.

## 8. Assessing Cost Across Load and Failure Scenarios

A config tuned purely for average load may fail peaks or partial outages. Build a scenario table comparing capacity, SLOs, and cost.

| Scenario | Demand | Capacity to Verify | Costs to Inspect |
|---|---|---|---|
| Normal | Everyday load | Baseline capacity and latency | Baseline compute, database, storage |
| Peak | Forecast high points | Throughput and headroom at peak | Scale-out, database tier, and network |
| Burst | Rapid short-term surge | Queues, admission control, autoscaling lag | Ephemeral resources and backlog drain cost |
| Growth | Monthly/quarterly growth | Projected date hitting capacity limit | Stepwise expansion costs |
| N-1 | Loss of instance or zone | Surviving capacity and SLOs | Standbys, replicas, and cross-zone traffic |
| Dependency degradation | Slow database/provider | Degraded throughput and queue caps | Retries, extra compute, and incident response |
| Recovery | Post-overload recovery | Queue drain speed without secondary bursts | Temporary resources to clear backlog |

### Using Scenarios to Set Expansion Triggers

A capacity plan can set triggers when:

- Next-period peak forecast approaches verified capacity limits.
- N-1 headroom drops below approved margins.
- Queue age or latency climbs steadily despite flat throughput.
- Autoscaling frequently hits max replicas.
- Database connections, storage IOPS, or network egress near ceilings.
- Unit cost climbs abnormally due to retries, queries, or data transfer.
- Load growth exceeds forecast assumptions.

Tie every trigger to an owner, action, and response time. Unowned capacity alerts without scaling procedures will not prevent outages.

## 9. Analyzing Trade-Offs Across Cost, Performance, and Reliability

Capacity decisions involve trade-offs. The goal is not minimizing every bill, but hitting required service levels at reasonable total cost and risk.

### Common Options

**Scale up** raises CPU, memory, or component tiers. Simple yet bounded by max instance sizes, creates single points of failure, and jumps in cost steps.

**Scale out** adds instances or workers. Boosts parallelism and fault distribution, yet requires checking state sharing, database capacity, networking, licensing, and orchestration overhead.

**Caching** trims repeated queries or computation. Balances freshness, invalidation, memory cost, and cache-miss behavior.

**Asynchronous processing** decouples intake from heavy execution. Must account for broker costs, storage, consumer lag, retries, and reconciliation.

**Multi-zone / multi-region** boosts fault tolerance. Raises replica, replication, network, and DR testing costs; align with criticality and RTO/RPO.

**Rate limiting / admission control** caps load to protect essential features. Rejects some requests while holding SLOs for priority flows.

### Comparing Marginal Returns

When adding one unit of resource, ask:

- How much additional throughput does it yield?
- How do latency and error rates change?
- Does the bottleneck move to the database or network?
- Does cost rise linearly or in steps?
- In which real scenarios does the extra capacity help?
- Is optimizing code or queries cheaper?

When trimming resources, ask:

- At what load level do SLOs begin breaking?
- Does N-1 capacity remain sufficient?
- Can scale-out timing still weather bursts?
- Is the risk of reduced headroom acceptable?
- Can non-essential features be throttled instead of shrinking global capacity?

Approve changes only after measuring impact and defining rollback rules. Never rightsize from low average CPU when p99 latency, queues, or failover capacity show resources are vital during critical windows.

## 10. Example: Reconciling Capacity and Cost for an Order API

Suppose an Order API faces a 700 requests/second peak forecast next quarter. Illustrative service objectives:

- p95 latency at or below 300 ms for order creation.
- Business success rate at least 99.9% for valid requests.
- Service handles essential load when one zone fails.
- Zero duplicate orders or confirmed transactions when payment state is unknown.

The team tests a three-zone setup with a managed database and queues for notifications. After a 60-minute load test at 1,000 requests/second, results show:

| Metric | Test Result | Criterion |
|---|---|---|
| Completed throughput | 1,000 requests/s | Meets test target load |
| p95 latency | 240 ms | At or below 300 ms |
| Technical error rate | 0.04% | Within test threshold |
| Business success rate | 99.96% | At least 99.9% |
| Peak CPU | 68% | Remaining headroom |
| Peak memory | 72% | No continuous growth trend |
| Database connection usage | 65% of budget | Below ceiling |
| Queue age | 1.8 s at p95 | Within async task business limit |

Under single-zone loss testing, surviving sustainable capacity measures 850 requests/second with 270 ms p95 and 99.93% business success rate. Against the 700 requests/second peak forecast, N-1 headroom is:

\[
\frac{850 - 700}{700} \times 100\% \approx 21.4\%
\]

This confirms the configuration meets forecast load under the tested N-1 scenario within the report's conditions and limits.

### Comparing Cost Options

Suppose the team evaluates three options under identical workloads and budget periods (illustrative figures):

| Option | Monthly Cost | Normal Capacity | N-1 Capacity | SLO at Forecast Peak | Assessment |
|---|---:|---:|---:|---|---|
| A – Current config | 48,000 | 1,000 req/s | 850 req/s | Passes | Has N-1 headroom |
| B – Fewer replicas and lower DB tier | 39,000 | 820 req/s | 620 req/s | May pass normally; fails N-1 at 700 req/s | Cheaper yet risks shortfall on zone loss |
| C – Tuned queries and cache, resilient topology kept | 43,500 | 1,080 req/s | 900 req/s | Passes | Lower cost than A and higher verified capacity |

Option B cuts costs 18.75% vs. A yet drops N-1 capacity below peak forecast. If surviving zone loss for essential traffic is mandatory, B fails readiness. Option C trims cost ~9.4% vs. A with better capacity in this example; still verify cache freshness, invalidation, and cache-failure behavior.

### Unit Cost

Suppose the service completes 16 million successful orders in the period. Using the monthly costs above:

| Option | Monthly Cost | Successful Orders | Cost / Order |
|---|---:|---:|---:|
| A | 48,000 | 16,000,000 | 0.00300 |
| B | 39,000 | 15,200,000 | 0.00257 |
| C | 43,500 | 16,000,000 | 0.00272 |

Option B shows a lower nominal unit cost here yet fails N-1 capacity at forecast load. If an outage depresses transaction success rates, cost per successful outcome climbs and nominal savings vanish. Decisions must rest on mandatory service criteria, not monthly bills alone.

## 11. Evidence Reliability and Conclusion Limits

Capacity evidence holds only within tested conditions. ORR reviewers must see what was measured, what is modeled forecast, and what remains unverified.

### Assessing Evidence Quality

Reliable evidence packages should:

- Use representative workloads and properly sized datasets.
- Record software versions, configs, and environment limits.
- Run long enough to expose cumulative issues like leaks or queue drift.
- Measure latency, throughput, errors, business outcomes, and resources together.
- Test N-1 or degraded modes when required by service commitments.
- Be reproducible or explain run-to-run variance.
- Archive raw metrics, dashboards, traces, logs, and reports.
- Explicitly list test gaps—e.g., untested multi-region failover or seasonal spikes.

### Separating Measurement from Forecast

- **Measured:** directly observed in testing or production.
- **Derived:** computed from measured data using a stated formula.
- **Forecast:** projected from trends or business plans.
- **Assumption:** unverified premise.
- **Target:** approved objective not necessarily achieved yet.
- **Unknown:** insufficient data to conclude.

Never present forecasts as measured capacity. If peak forecast is 700 requests/second without a matching load test, clearly state proven capacity and the remaining gap.

### Avoiding Over-Extrapolation from Benchmarks

A microbenchmark on one function or database query does not represent the end-to-end system. Combining components introduces network overhead, serialization, transactions, locks, retries, and queues. When modeling end-to-end service capacity from component benchmarks, document the model and calibrate it with integration tests or production telemetry.

## 12. Nine-Step Reconciliation Process

Organize reconciliation into nine steps:

1. **Identify the service and outcomes to protect.** Define business flows, users, criticality, and environment scope.
2. **Define SLIs/SLOs and recovery requirements.** Document latency, success rate, availability, freshness, RTO/RPO, and mandatory constraints.
3. **Build workload profiles and forecasts.** Specify normal, peak, burst, growth, and N-1 loads with sources and confidence.
4. **Design capacity tests.** Choose request mix, data, config, duration, and pass criteria.
5. **Measure sustainable capacity.** Find the SLO-compliant operating range, saturation point, and bottlenecks.
6. **Calculate headroom.** Compare normal and degraded/N-1 capacity against forecasts; verify autoscaling lead times.
7. **Compute TCO and unit costs.** Include compute, storage, network, licensing, observability, resilience, and operations.
8. **Compare options and trade-offs.** Evaluate capacity, SLOs, risk, cost, and scalability on the same workload.
9. **Record decisions and review triggers.** Select the option, owners, budget, scaling triggers, rollback criteria, and re-test dates.

~~~mermaid
flowchart TD
    A["Define business flows and SLOs"] --> B["Build workload profile and forecast"]
    B --> C["Design and run capacity tests"]
    C --> D["Determine sustainable capacity"]
    D --> E["Calculate normal and N-1 headroom"]
    E --> F["Compute TCO and unit cost"]
    F --> G["Compare options"]
    G --> H{"Meets SLOs and risk bounds?"}
    H -->|"Yes"| I["Record decision and submit to ORR"]
    H -->|"No"| J["Optimize, add capacity, or cap load"]
    J --> C
    I --> K["Monitor forecasts, cost, and scaling triggers"]
~~~

### Decision Record Requirements

A capacity decision should document:

- Selected option and evaluated alternatives.
- Workload and forecast used in evaluation.
- Verified normal and N-1 capacity.
- SLIs/SLOs, headroom, and verified limits.
- Total cost, currency, billing period, and unit cost.
- Residual risks and acceptance conditions.
- Service owner, capacity owner, and budget approver.
- Triggers for scaling or re-optimization.
- Next measurement date and test report links.

## 13. Integrating Results into the Operational Readiness Review

The ORR reviews capacity alongside ownership, architecture, dependencies, observability, alerting, runbooks, and incident response. A service passing capacity tests without monitoring owners or scaling procedures is still unready for operations.

Questions to answer:

- Do SLOs reflect user experience and critical business processes?
- Do test workloads match production request mixes and datasets?
- Was sustainable capacity measured over an appropriate duration?
- Are bottlenecks and SLO-violation inflection points identified?
- Do normal and N-1 capacities meet forecast peaks?
- Does headroom have justification, an owner, and review triggers?
- Is autoscaling fast enough and are quotas confirmed?
- Does TCO include resilience, networking, observability, and operations?
- Do unit costs use successful business outcomes in the denominator?
- Do cost-saving options preserve SLOs, RTO/RPO, and data integrity?
- Do dashboards and alerts catch saturation, queue growth, and cost anomalies early?
- Do runbooks cover load shedding, rate limiting, scaling, rollback, and recovery verification?

Three ORR outcomes can be used:

| Status | Interpretation |
|---|---|
| **Ready** | Verified capacity meets forecasts and SLOs; headroom fits risk; costs are understood with monitoring in place |
| **Ready with actions** | Minor gaps exist within accepted risk, backed by mitigations, owners, deadlines, and approver sign-off |
| **Not ready** | Insufficient capacity proven for essential load, SLOs fail, N-1 falls short of mandatory targets, or bottlenecks lack remediation plans |

High cost does not automatically make a service Not ready, though it may prompt budget review. Low cost does not validate an option if achieved by dropping reliability requirements or creating unacceptable risk.

## 14. Maintaining Capacity and Cost Post-Release

Demand, platform pricing, architecture, and workloads evolve. Keep capacity plans updated with production telemetry and business plans.

Review whenever:

- Load or request mix shifts substantially.
- p95/p99 latency, error rates, or queue age trend worse.
- Autoscaling repeatedly hits caps.
- Databases, networks, storage, or providers approach saturation.
- Unit cost climbs without matching gains in successful transactions.
- New tenants, regions, or features launch.
- SLOs, RTO/RPO, or criticality tiers change.
- Vendor pricing, quotas, or tiers change.
- Incidents, load tests, or failover drills contradict plan assumptions.

### Capacity and Cost Dashboards

An effective dashboard combines:

- Forecast load vs. measured throughput.
- Verified capacity and headroom per failure scenario.
- Latency percentiles, error rates, and business success.
- CPU, memory, database, storage, network, and queue saturation.
- Autoscaling events, max replicas, and quotas.
- Total cost, cost per successful transaction, and unit cost trends.
- Cost anomalies and idle resources.
- Scaling triggers, owners, and next review date.

Avoid optimizing on a single metric. Low CPU does not mean spare capacity if the database is saturated; lower cost does not mean better efficiency if success rates drop; higher throughput means nothing if latency breaks or data corrupts.

## 15. Common Mistakes

**Treating benchmarks as production proof.** Benchmarks omit realistic mixes, dependencies, datasets, and topologies. Run integration tests and state limits.

**Focusing solely on peak throughput.** Brief peaks do not prove SLO sustainability. Measure sustainable capacity and soak behavior.

**Confusing forecasts with measured capacity.** Forecasts state demand, not proven capability. Keep the two clearly separated.

**Ignoring N-1 and degraded modes.** Normal capacity may pass while zone loss or slow dependencies break the service.

**Comparing only monthly bills.** Total bills hide cost per successful outcome and resilience margins.

**Rightsizing from average CPU.** Bottlenecks often sit in databases, locks, queues, networks, or connection pools. Inspect the whole processing path.

**Cutting reserve resources without testing.** Headroom may be shielding SLOs during bursts or failovers. Re-measure remaining capacity after trims.

**Omitting shared costs.** Network egress, logging, licenses, backups, and support often vanish from reports, skewing comparisons.

**Failing to assign owners and triggers.** A capacity plan lacking monitoring owners and scaling thresholds quickly goes stale.

**Skipping re-measurement after optimizations.** Tuning caches, queries, instance types, or autoscaling shifts bottlenecks. Re-verify every option with fresh evidence.

## Conclusion

Reconciling verified capacity against cost and service objectives requires bringing three inputs into one shared context: representative workloads, explicit quality targets, and transparently allocated costs. Measure sustainable capacity through appropriate load, stress, soak, and failover tests; compare headroom against forecasts across both normal and degraded states; and include resilience, operations, and completed business value in cost calculations.

Sound decisions rest on options proven to meet SLOs and recovery targets, holding ample headroom for expected variance, backed by clear unit economics, and paired with owners and review triggers. Together, this evidence equips the ORR to determine whether a service can run sustainably in production at acceptable cost and risk.
