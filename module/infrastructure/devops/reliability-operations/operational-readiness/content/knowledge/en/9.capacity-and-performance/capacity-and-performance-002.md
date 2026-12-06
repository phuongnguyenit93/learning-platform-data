# Establishing Baselines for Latency, Throughput, and Resource Utilization

A service can pass functional tests and still fail under production load. As user count grows, response times can stretch, queues can build up, connection pools can exhaust, or CPU can be throttled. If a team does not know how the system behaves under normal conditions and at what load level it begins to degrade, it is difficult to forecast capacity, configure alerts, or decide whether a release is safe.

A **performance baseline** is a set of measurements representing a service's behavior under a clearly described workload and set of environmental conditions. Baselines typically focus on three signal groups: latency, throughput, and resource utilization. They help teams compare versions, detect regressions, estimate capacity, and set evidence-based operational thresholds.

A baseline is not a single number, nor is it automatically an SLO. A trustworthy baseline must be tied to a load scenario, dataset, infrastructure configuration, software version, dependencies, and measurement timestamp. In Operational Readiness, teams need a sufficiently representative baseline to demonstrate that the service can handle expected load within agreed quality limits.

## 1. Three Core Metric Groups

### Latency

Latency is the time from when an operation starts until a result is returned or completed per the measurement definition. For synchronous APIs, it may be measured from when a request reaches the service entry point until the response is sent. For background processing, define the time from when work is accepted until completion.

Latency is typically expressed in milliseconds or seconds. Explicitly state the start point, end point, and whether wait time at gateways, queues, or dependencies is included.

### Throughput

Throughput is the amount of work a system completes per unit of time. Depending on the service, it may be measured in requests/second (RPS), transactions/second (TPS), messages/second, jobs/minute, or records/second.

Distinguish incoming requests from successfully completed requests. A system might receive 5,000 requests/second yet complete only 3,000 requests/second; the rest are waiting, timing out, or failing. For capacity, completed throughput and result quality matter more than the number of requests pushed into the system.

### Resource Utilization

Resource utilization describes how much resource a workload consumes relative to allocated capacity or limits. Commonly monitored resources include:

- CPU usage, CPU throttling, and run queue.
- Memory working set, heap, garbage collection, and OOM events.
- Disk capacity, IOPS, throughput, latency, and queue depth.
- Network bandwidth, packet loss, connection counts, and retransmissions.
- Database connections, query latency, locks, I/O, and replication lag.
- Thread pools, connection pools, worker concurrency, and queue depth.
- Container requests/limits, node allocatable resources, and pod scheduling.

High utilization is not always a defect; a system can use CPU efficiently at high levels while latency remains stable. Conversely, low utilization does not prove a service is healthy if requests are waiting on locks, hitting quota limits, or blocked by a slow external dependency.

## 2. How Does a Baseline Differ from an SLO and a Capacity Limit?

These three concepts are related but serve different purposes:

| Concept | Question Answered | Example |
|---|---|---|
| Performance baseline | How is the system performing under the described workload and environment? | p95 latency 180 ms at 800 RPS, 55% CPU |
| SLO | What level of quality must the service maintain? | 99% of requests complete under 300 ms over 30 days |
| Capacity limit | How far can the system scale before violating quality targets or exhausting resources? | Around 1,200 RPS before p95 exceeds 300 ms |

A baseline provides observed data. An SLO expresses quality objectives. A capacity limit is the practical boundary determined through testing and operations. Do not adopt the current baseline as an SLO without considering user needs, and do not treat theoretical infrastructure limits as committable capacity.

## 3. Defining the Workload Before Measuring

Measurements are meaningful only when you know what work the system is performing. Two tests at the same RPS can yield vastly different results if one only reads from cache while the other writes to the database, calls a payment provider, and publishes messages.

Before building a baseline, describe the workload:

1. **Operation mix:** percentages of reads/writes, API endpoints, transactions, or job types.
2. **Data sizes:** request payloads, response sizes, record counts, and data distribution.
3. **Concurrency:** concurrent users, connections, workers, or active requests.
4. **Traffic pattern:** steady load, bursts, peak hours, batch windows, and seasonality.
5. **Distribution:** traffic by tenant, region, user group, or transaction type.
6. **Dependencies:** call counts, timeouts, retries, cache hit ratios, and load generated on downstream systems.
7. **User behavior:** think time, session length, abandonment rate, and client retry behavior.
8. **Data state:** database size, warm/cold cache state, indexes, and fragmentation level.

Select scenarios representing critical business flows and cases with differing processing costs. For example, in an Order API, creating an order may trigger database writes and payment calls; order lookup primarily reads data; summary reports may execute heavy queries. Never use a single lightweight endpoint to represent the entire service.

## 4. Measuring Latency Properly

### Do Not Look Only at Averages

Average latency is easy to understand, but it can mask a subset of very slow requests. For example, 95% of requests finish in 100 ms while the remaining 5% take 3 seconds; the mean may obscure the experience of affected users.

Track latency distributions and percentiles:

- **p50:** half of requests finish at or below this value; represents typical experience.
- **p90:** 90% of requests finish at or below this value.
- **p95:** 95% of requests finish at or below this value; often useful for tracking the distribution tail.
- **p99:** 99% of requests finish at or below this value; sensitive to very slow requests.
- **Maximum:** the slowest request in the measurement set; easily skewed by a single outlier but helpful for investigation.

Percentiles must be computed from sufficiently granular distribution data, such as compatible histograms or appropriate raw observations. Do not average per-instance p95 values to derive system-wide p95. When aggregating across instances or regions, use histograms with compatible buckets or statistical methods that preserve the true distribution.

### Measure Where Users Experience Latency

Application-level latency may be low while users still wait a long time due to DNS, TLS handshakes, gateways, networks, queues, or clients. Distinguish among:

- End-to-end latency from the user's perspective.
- Server-side request latency at the service.
- Dependency latency for databases, caches, external APIs, and brokers.
- Queue wait time and processing time for asynchronous work.

Distributed tracing helps break down time span by span. However, sampling can omit some requests, and traces do not replace aggregated metrics for tracking trends.

### Segmenting Data

Do not view only aggregate latency if a critical endpoint or tenant can be masked by the rest of the traffic. Segment by route, transaction type, region, version, status code, or service tier. Avoid creating labels with excessive cardinality or containing personal data.

## 5. Measuring Throughput and Processing Quality

Throughput should be measured where work actually completes. For APIs, separate:

- Incoming request rate.
- Completed request rate.
- Successful request rate.
- Failed or timed-out request rate.
- Retry rate and rejected request rate.

For asynchronous systems, track:

- Messages or jobs published.
- Messages or jobs consumed and completed.
- Processing rate by consumer group.
- Queue depth and oldest message age.
- Dead-letter counts and retry counts.

High throughput does not equate to high capacity if the system is generating errors, dropping messages, or accumulating backlog. A worker can consume messages quickly while processing business logic incorrectly; pair completion counts with correctness and flow SLIs.

In testing, avoid measuring only how fast producers send data. Measure how fast the system completes work and how long it takes backlog to return to normal levels after a burst.

## 6. Measuring Utilization and Saturation

Utilization shows how much of a resource is used; saturation shows whether a resource is contended or whether work is waiting in line. View both concepts together.

| Resource | Metrics to Observe | Degradation Signs |
|---|---|---|
| CPU | Usage, throttling, run queue, load | Sustained CPU throttling, growing runnable queue, rising latency |
| Memory | Working set, heap, GC pauses, OOM | Continuous GC, memory pressure, container OOMKilled |
| Disk | IOPS, throughput, latency, queue depth, free space | Rising I/O wait, growing queues, disk space or inode exhaustion |
| Network | Bandwidth, packet loss, retransmits, connections | Packet loss, retransmissions, bandwidth or connection saturation |
| Database | Active connections, pool wait, query latency, lock wait | Pool exhaustion, prolonged locks, slow queries, replication lag |
| Thread/worker | Active threads, queue wait, rejected tasks | Pool saturation, long task waits, or task rejections |
| Message broker | Queue depth, consumer lag, disk and partition usage | Continuously growing backlog, message age exceeding deadline |
| Kubernetes | Pod resources, node pressure, pending pods, restarts | Pending pods, throttling, eviction, or node resource exhaustion |

For example: CPU at 45% accompanied by sharply rising request latency may be caused by an exhausted database connection pool. If you only alert on CPU, the team will miss the root cause. A baseline must cover all resources and wait points relevant to the business flow.

## 7. Standardizing Measurement Conditions

To compare baselines across runs, hold constant or record conditions that can affect results:

- Application version, commit, image digest, and configuration.
- Instance type, replica count, CPU/memory limits, and autoscaling policy.
- Runtime, operating system, database, and middleware versions.
- Region, availability zone, network topology, and storage class.
- Data size, cache state, and indexes.
- Dependency versions, quotas, and external limits.
- Load generator hardware, execution location, and network configuration.
- Run duration, warm-up, measurement window, and collection timestamps.

If any of these conditions change, document it in the results. Do not conclude one version is faster solely from two runs on different configurations or datasets.

The load generator itself can become a bottleneck. If the load-generating host runs out of CPU, network, or connections before the service hits its limit, results will understate system capacity. Monitor the generator and distribute load across multiple workers when necessary.

## 8. Process for Building a Baseline

A baseline process can follow these steps:

1. **Select critical journeys:** identify representative user endpoints, transactions, or jobs.
2. **Describe the workload:** operation mix, payloads, concurrency, traffic patterns, and dependencies.
3. **Select metrics:** latency percentiles, completed throughput, error rate, utilization, and saturation.
4. **Define the environment:** record versions, configurations, resources, data, and network conditions.
5. **Warm up the system:** allow caches, JIT, connection pools, and runtime to reach steady state where appropriate.
6. **Run steady workload:** sustain load long enough to capture representative distributions rather than just the first few seconds.
7. **Ramp load under control:** observe where latency, error rate, or saturation starts deteriorating.
8. **Repeat:** execute multiple runs or at appropriate intervals to assess variance.
9. **Analyze:** locate bottlenecks and establish capacity under required quality conditions.
10. **Record the baseline:** document results, conditions, limits, assumptions, owner, and measurement date.

A baseline should include averages as well as distributions and variance. For workloads that shift by hour or day, build baselines per profile rather than relying on a single value.

## 9. Types of Performance Testing

| Test Type | Purpose | How to Run |
|---|---|---|
| Smoke performance test | Confirm the service meets minimum performance after build/deploy | Low load, short duration, check for obvious configuration errors |
| Load test | Measure behavior at expected normal or known peak load | Ramp to target level, hold steady, and measure latency/throughput |
| Stress test | Find limits and behavior when exceeding design load | Increase load beyond expectations, observe degradation and recovery |
| Spike test | Verify response to sudden bursts | Rapidly jump from low baseline to peak and drop back down |
| Soak test | Detect issues that accumulate over time | Sustain steady load for long durations, monitor memory, leaks, queues, and resources |
| Scalability test | Evaluate effectiveness of adding resources or replicas | Increase capacity in steps and compare throughput/latency |
| Failover/performance test | Verify performance when part of the system loses service capability | Remove a node/zone/dependency in a controlled manner in a suitable environment |

Different test types answer different questions. Load tests verify expected load; stress tests find breaking points; soak tests uncover cumulative faults; scalability tests reveal whether adding resources yields additional capacity. Never rely on a single short load test to conclude a service can run stably for days.

## 10. Finding Bottlenecks Along the Request Path

When latency climbs or throughput stops growing despite rising load, identify which component limits the end-to-end system. A request may traverse a gateway, application, cache, database, message broker, and external APIs. A bottleneck in one component can force others to wait and consume resources.

An investigation approach:

1. Compare end-to-end latency against individual span durations in traces.
2. Check queue wait, thread pools, connection pools, and lock wait.
3. Compare incoming throughput, completed throughput, and error rates at each tier.
4. Inspect CPU, memory, I/O, network, and throttling at the node/container level.
5. Check dependency latency, quotas, and retries.
6. Identify which resource saturates first and when it begins.
7. Change one factor at a time in controlled experiments to validate hypotheses.

Do not immediately add CPU or replicas whenever latency rises. If the bottleneck is a database lock or an external API, adding application instances can increase contention and worsen the situation.

## 11. Estimating Capacity and Headroom

Capacity should be defined as the highest load at which the service still meets its quality criteria—not the highest load before processes crash.

A simple model can be used:

\[
\text{Required Capacity} =
\text{Forecast Peak Load}
\times (1 + \text{Growth Allowance})
\]

Then compare against measured capacity while SLOs still hold, preserving headroom for variance and partial infrastructure failures.

For example, if the peak forecast is 800 RPS and the team anticipates 25% growth over the planning horizon, design load must consider at least 1,000 RPS. If one replica sustains 150 RPS while p95 stays within threshold, simple division yields roughly 7 replicas; however, production also needs headroom, load balancing margins, node limits, dependency capacity, and tolerance for losing a replica or zone. Thus, the final replica count must be verified through testing and an end-to-end capacity model.

Headroom is reserve capacity between current/forecast load and safety limits. Define headroom per critical resource, not CPU alone. If CPU has spare margin while database connections or storage IOPS are near their limit, the service still lacks usable capacity.

When planning, consider:

- Growth in users, data, and tenants.
- Hourly, daily, seasonal, and campaign peaks.
- Bursts from retries, batches, or data synchronization.
- Remaining capacity when losing a node, replica, or availability zone.
- Scaling lead time and platform quota limits.
- Data growth rates and storage/backup demands.
- Overhead from observability, security scanning, and maintenance.

## 12. Little's Law and the Relationship Between Latency, Throughput, and Concurrency

In a stable system, Little's Law describes the relationship between the average number of work items in the system, throughput, and residence time:

\[
L = \lambda W
\]

Where:

- \(L\): average number of requests or work items in the system.
- \(\lambda\): average throughput, in work items per second.
- \(W\): average time a work item spends in the system.

For example, if a service completes 200 requests/second and average time per request is 0.25 seconds, the average number of requests currently processing or waiting in the system is approximately 50.

This relationship explains why rising latency increases concurrent requests, holding more threads and connections and increasing pressure on memory and pools. However, Little's Law assumes a steady-state system and uses averages over the same scope; do not use it to derive p95 values or precisely predict behavior during unstable bursts.

## 13. Setting Thresholds and Alerts from the Baseline

Baselines allow alert thresholds to be grounded in actual behavior. Avoid applying one generic threshold to all services or alerting only when CPU exceeds 90%.

Combine:

- SLI/SLO: request success rate, latency below threshold, freshness, or job completion.
- Saturation: pool wait, queue depth, CPU throttling, memory pressure, disk latency.
- Burn rate: Error Budget consumption rate.
- Capacity trend: traffic growth and time remaining before hitting limits.
- Anomaly: significant deviation from baseline for the same time window, if data is sufficiently stable.

Thresholds need a sustained duration to avoid paging on brief spikes, without delaying alerts until users are severely impacted. For critical resources, set an early warning as headroom shrinks, followed by a critical alert when SLIs degrade.

Each alert needs an owner, severity, dashboard, runbook, and first action. Capacity alerts should lead to a decision: scale, shed load, throttle traffic, pause batches, or investigate a bottleneck.

## 14. Tracking Baselines Across Versions

Performance can shift after updates to code, runtime, dependencies, database schemas, or infrastructure. Store baselines by version and compare releases under matching conditions.

Comparison metrics may include:

- p50/p95/p99 latency.
- Completed throughput and success rate.
- CPU/memory per request or per transaction.
- Connection, thread, and queue wait times.
- Database query latency and I/O.
- Cost or resource consumption per unit of work.

You can establish a performance regression budget—for instance, capping acceptable p95 increases or throughput drops in the pipeline. Specific thresholds must account for natural measurement variance and SLO requirements. If a change falls within measurement noise, do not declare a regression from a single run.

When a regression is detected, determine whether it stems from source code, configuration, dependencies, data, or the test environment. Canary and progressive rollouts help observe differences on a slice of traffic before scaling broadly.

## 15. Example: Establishing a Baseline for the Order API

Suppose the Order API has three main flows: order creation, order lookup, and receiving status updates from a message broker. The team defines an expected production workload of 60% lookups, 25% order creations, and 15% status updates. Payloads, data, and dependencies are prepared close to real production conditions.

After warm-up and running steady load at 800 RPS, the team records:

| Metric | Sample Baseline |
|---|---:|
| p50 latency | 75 ms |
| p95 latency | 180 ms |
| p99 latency | 310 ms |
| Completed throughput | 799.6 requests/second |
| Success rate | 99.95% |
| Application CPU | 55% |
| Memory working set | 62% of limit |
| Database connection pool usage | 68% |
| Highest queue age | 1.2 seconds |

These are illustrative hypothetical figures to show how a baseline is documented, not targets for every API. Teams must record test conditions and verify metrics against real workloads.

When load increases to 1,100 RPS, p95 jumps to 420 ms, pool wait rises, and success rate drops. Application CPU remains below 70%. Traces show database wait time climbing sharply. The team identifies database connections/I/O as the bottleneck before application CPU saturates.

Based on this finding, the team should not simply add application replicas. They need to inspect queries, indexes, transaction duration, pool sizing, and database capacity. After optimizing, re-run the test to confirm throughput improves while p95, error rate, and database saturation remain within limits.

## 16. Bringing Performance Baselines into the Operational Readiness Review

The ORR must verify whether the baseline is representative of expected load and reproducible. A dashboard screenshot without workload details, versions, and measurement conditions is weak evidence.

| Review Domain | Question to Answer | Suitable Evidence |
|---|---|---|
| Workload | Does the scenario represent production journeys and load? | Workload profile, traffic mix, payloads, and concurrency |
| Measurement | Where are latency, throughput, and utilization measured? | Metric definitions, dashboards, traces, and load test reports |
| Distribution | Are percentiles and error rates tracked, not just averages? | Histograms, p50/p95/p99, and success/failure breakdowns |
| Environment | Are test conditions close to production and documented? | Versions, instance types, configs, data size, region, and dependencies |
| Capacity | Have degradation points and headroom been identified? | Load/stress tests, capacity model, quotas, and forecasts |
| Saturation | Are non-CPU bottlenecks monitored? | Pool, queue, I/O, memory, network, and database metrics |
| Resilience | How does the system preserve quality when losing partial resources? | Failover/performance tests and recovery evidence |
| Regression | Is performance compared across releases? | Versioned baselines, CI results, and rollout guardrails |
| Operations | Who receives alerts and takes action when headroom shrinks? | Alert policies, dashboards, runbooks, and owners |

Before the review, the Technical Owner should prepare the workload profile, load test results, versioned baselines, known limits, capacity forecasts, open bottlenecks, and post-release monitoring plan.

If production-like load cannot yet be run, explicitly state test environment limitations, assumptions needing verification, and the post-deployment measurement plan. Do not present staging numbers as definitive proof of production capacity if resources or dependencies differ materially.

## 17. Common Mistakes

- **Recording only average latency:** hides the tail distribution and very slow requests.
- **Measuring incoming requests instead of completed requests:** throughput looks high even as backlogs and errors grow.
- **Monitoring only CPU:** misses database pools, locks, disk I/O, network, or queue saturation.
- **Using unrepresentative workloads:** testing only lightweight endpoints or overly small payloads.
- **Omitting environmental conditions:** prevents meaningful comparisons across test runs.
- **Skipping warm-up or ignoring cache state:** results fluctuate because JIT, caches, and connection pools are not stabilized.
- **Letting the load generator become the bottleneck:** measurements reflect generator limits instead of the service.
- **Applying one threshold to all services:** ignores SLOs, workloads, and criticality.
- **Assuming low utilization means sufficient capacity:** bottlenecks may exist in dependencies or quotas.
- **Adding replicas without finding the bottleneck:** can increase load on databases or shared components.
- **Skipping soak or spike tests:** misses leaks, backlogs, and sudden traffic surge behavior.
- **Not saving baselines by version:** makes post-release regressions hard to detect.

## 18. Pre-Production Baseline Checklist

1. Critical business journeys and representative workload profiles are defined.
2. Traffic mix, payloads, concurrency, bursts, data, and dependencies are documented.
3. p50/p95/p99 latency, completed throughput, and success/error rates are captured.
4. Resource utilization and saturation cover CPU, memory, disk, network, database, pools, and queues.
5. Measurements capture user-experienced points and isolate dependency timings where needed.
6. Application version, config, infrastructure, dataset, and test conditions are recorded.
7. Load generators have ample capacity and do not constrain results.
8. Load tests have run at forecast load; stress/spike/soak tests match risk level.
9. Bottlenecks and capacity at required quality levels are identified.
10. Headroom covers growth, bursts, and partial infrastructure loss.
11. Versioned baselines and performance regression detection are in place.
12. Alerts have owners, thresholds, dashboards, and runbooks.
13. Capacity forecasts, quota limits, and scaling plans are documented.
14. Test environment risks and limitations are clearly noted in the ORR.

A performance baseline is actionable when the team knows which workload produced the numbers, how the system was configured, where limits appear, and when quality begins to degrade. From there, teams can forecast capacity, set appropriate alerts, and make production readiness decisions grounded in data rather than guesswork.
