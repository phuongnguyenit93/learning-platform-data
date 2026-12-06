# Testing Normal, Peak, and Spike Loads

A service may perform fine with a handful of test users yet still overload in production. Low average CPU in staging also does not prove a system can survive peak hours, a traffic-boosting campaign, or multiple background jobs running concurrently. To evaluate capacity before go-live, teams must test against load patterns reflecting how the service is actually used: **normal load**, **peak load**, and **spike load**.

These three load patterns answer different questions. Normal load shows whether the system operates stably under typical conditions. Peak load shows whether the service maintains quality under high, predictable demand. Spike load shows how the system reacts when traffic surges rapidly—before autoscaling and dependencies have time to adapt. A readiness test suite must model all three, define pass criteria beforehand, and tie results to SLIs/SLOs, capacity, alerts, and degradation plans.

## 1. Distinguishing the Load Patterns to Test

### Normal (Steady-State) Load

Normal load is the traffic volume and transaction mix seen under typical operating conditions. This load varies across hours, days, or user groups, but sits below the upper bounds of the forecast.

Normal load testing confirms that:

- The service maintains SLIs/SLOs under day-to-day operations.
- CPU, memory, network, connection pools, workers, and databases operate at reasonable utilization.
- Queues and background tasks do not accumulate backlog over time.
- Caching, connection reuse, and optimization mechanisms work as intended.
- Dashboards, alerts, and logging accurately reflect normal behavior.

Do not run normal load for only a few minutes. A test must run long enough for the system to reach steady state, observe background processing cycles, and uncover resource leaks or gradual backlog growth.

### Peak Load

Peak load is the highest predictable traffic volume under normal business conditions or known events—such as peak hours, start of the workday, billing cycles, launch days, or scheduled campaigns.

Peak load testing confirms that:

- The service still meets SLOs or accepted degradation levels at the highest forecast load.
- Application and dependency capacity suffice for peak traffic.
- Autoscaling, load balancing, database pools, and quotas do not become bottlenecks.
- Remaining headroom can absorb variance and partial infrastructure loss.
- Operational costs and limits at high load remain within expectations.

Peak load is not necessarily a brief spike. It may persist for tens of minutes or several hours. A system might survive a short peak yet fail under sustained high load due to thermal throttling, memory pressure, connection leaks, storage IOPS, or queue backlog.

### Spike / Burst Load

Spike load occurs when traffic jumps rapidly from low or normal levels to very high levels in a short period. Examples include users flooding in when a sale opens, push notifications sent simultaneously to many customers, or workers retrying in unison after a dependency recovers.

Spike testing confirms:

- Whether the system preserves core functionality when traffic rises faster than scaling speed.
- Whether load balancers, ingress, connection accept queues, thread pools, and databases survive the initial burst.
- Whether autoscaling detects and provisions capacity quickly enough.
- Whether rate limits, queues, backpressure, and graceful degradation protect the service.
- Whether, once the spike ends, the system drains backlog and returns to steady state.

Spike tests must simulate the rate of load increase, not just total requests. Jumping from 100 to 2,000 requests/second in 30 seconds has a very different impact from ramping gradually to the same level over 20 minutes.

### Related Test Types

| Test Type | Objective | Key Distinction |
|---|---|---|
| Load test | Measure behavior at expected load levels | Includes normal load, peak load, and other profiles |
| Stress test | Find limits or breaking points | Pushes load beyond design levels to observe how the system fails |
| Spike test | Verify reaction to very rapid load changes | Focuses on traffic ramp-up/down speed and scaling time |
| Soak/endurance test | Detect issues that accumulate over time | Sustains steady load for extended periods |
| Scalability test | Evaluate capacity gains from adding resources | Compares throughput/latency when scaling horizontally or vertically |
| Capacity test | Determine maximum load still meeting criteria | Used for capacity planning and headroom |

Test types can be combined, but objectives, load profiles, and pass/fail criteria must be documented separately so reviewers understand what each result proves.

## 2. Modeling Workloads from Real Behavior

A test is only valuable when the workload closely mirrors how the service operates in production. Hammering a single endpoint with tiny payloads can produce high throughput without reflecting real transactions where requests pass through auth, cache, databases, brokers, and multiple dependencies.

### Identifying Journeys and Transaction Ratios

List primary business flows and their relative shares. For example, in an e-commerce system:

| Journey | Assumed Share | Load Characteristics |
|---|---:|---|
| Browse catalog/products | 45% | Heavy read traffic, benefits from caching |
| Search | 20% | Diverse queries, load on search cluster |
| Login/authentication | 10% | Can surge sharply at campaign start |
| Create order | 15% | Data writes, inventory checks, and event publishing |
| Payment | 5% | External dependency, requires idempotency and timeouts |
| Check order status | 5% | Data reads and potential downstream calls |

These ratios are illustrative examples. Use access logs, analytics, tracing, business metrics, or owner-approved forecasts. If historical data is unavailable, state assumptions explicitly and test multiple plausible profiles.

### Modeling Request Rate and Concurrency

Two common quantities are used:

- **Arrival rate:** number of requests or transactions starting per unit time, e.g., requests/second.
- **Concurrency:** number of requests being processed or waiting at the same point in time.

By Little's Law under steady-state conditions:

\[
L = \lambda \times W
\]

Where \(L\) is the average number of requests in the system, \(\lambda\) is the arrival rate, and \(W\) is the average completion time. For example, if a system receives 500 requests/second and average residence time is 0.2 seconds, average concurrency is approximately 100 requests. When latency rises, concurrency also rises if arrival rate remains constant.

Do not equate virtual users with requests/second. One virtual user may wait during think time, call multiple endpoints, or issue parallel requests. Configure the test tool according to the load model matching your goal.

### Open vs. Closed Workloads

- **Closed workload model:** concurrent users remain fixed; users typically wait for one request to finish before sending the next. When the system slows down, the send rate drops automatically, masking the system's inability to meet the target arrival rate.
- **Open workload model:** requests start at a configured arrival rate, largely independent of prior request completion times. This model fits scenarios simulating independent arrivals from external users or systems.

For services receiving traffic by arrival rate, an open model typically evaluates fixed-arrival-rate behavior more accurately. Watch out for *coordinated omission*: if a tool only sends a new request after the prior one completes, slow periods are undersampled and measured latency appears artificially lower than real user experience.

### Payloads, Data, and Diversity

The workload should have representative payloads and datasets:

- Average request/response sizes plus large/small size distributions.
- Record counts, cardinality, indexes, key hotness, and table sizes.
- Cache hit/miss ratios and cold data vs. cached data.
- Distribution of tenants, users, permissions, and business conditions.
- Success rates, business errors, timeouts, and canceled requests.
- Background jobs such as cleanup, reporting, consumers, schedulers, and backups if they run concurrently.

Avoid reusing a single user or key for every request if that creates artificial cache hits, lock contention, or hot partitions unlike production. Likewise, never use sensitive production data without protection processes; generate synthetic or anonymized data instead.

## 3. Designing Profiles for Normal, Peak, and Spike Loads

A test profile specifies load level, duration, transaction mix, ramp-up/down rates, and hold conditions. Store profiles so runs can be repeated and compared after changes.

### Normal Load Profile

Example hypothetical profile:

1. Warm up at 20% normal load for 5 minutes.
2. Ramp smoothly to 100% normal load over 10 minutes.
3. Hold load for 45 minutes to reach steady state.
4. Observe background tasks and queue draining.
5. Ramp down and verify resources return to baseline.

The goal is to establish baseline latency, throughput, error rate, and saturation while uncovering memory leaks, connection leaks, or accumulating backlogs.

### Peak Load Profile

A peak load profile should ramp quickly enough to reflect how traffic normally builds, then sustain load longer than an instantaneous peak. For example:

1. Warm up at 30% normal load.
2. Ramp to 100% peak load following expected traffic curves.
3. Hold peak load for 60–90 minutes or long enough to observe background cycles.
4. Introduce controlled dependency slowdown if headroom assessment requires it.
5. Ramp down and monitor recovery time.

Do not apply a single generic peak across all endpoints. Writes, searches, and cache reads may have different limits. Check both total load and per-flow distribution.

### Spike Profile

A spike profile must clearly define ramp slope and burst hold duration. For example:

1. Hold baseline at 100 requests/second for 10 minutes.
2. Ramp rapidly to 1,500 requests/second in 20 seconds.
3. Hold burst for 3 minutes.
4. Drop back to 100 requests/second over 30 seconds.
5. Monitor queues, autoscaling, connection pools, and drain time until stable.

Teams should test multiple spike shapes: an across-the-board traffic surge, a surge on one specific endpoint, a large tenant surge, or multiple background jobs starting together. A spike lasting a few seconds mainly tests connection accept queues and caches; a multi-minute burst also tests autoscaling, databases, and queues.

### Comparative Profile Example

| Attribute | Normal Load | Peak Load | Spike Load |
|---|---:|---:|---:|
| Assumed arrival rate | 300 req/s | 900 req/s | 100 → 1,500 req/s |
| Ramp-up | 10 minutes | 15 minutes | 20 seconds |
| Hold duration | 45 minutes | 90 minutes | 3 minutes |
| Ramp-down | 5 minutes | 10 minutes | 30 seconds |
| Primary question | Does it operate stably? | Can it sustain prolonged peak? | How does it absorb bursts and recover? |

These figures are illustrative examples, not universal recommended thresholds. Use actual traffic forecasts and service requirements to design real profiles.

## 4. Defining Pass Criteria Before Running

If you simply run a test and eyeball charts afterward, teams tend to rationalize whatever results appear. Document pass/fail criteria and abort thresholds before starting.

Typical criteria include:

- **Throughput:** reaches at least the forecast requests/second or transactions/second.
- **Latency:** p95/p99 remain within thresholds for critical journeys.
- **Error rate:** technical and business error rates stay below defined limits.
- **Availability/SLI:** no SLO violations within the defined test window and conditions.
- **Saturation:** CPU, memory, disk I/O, network, connection pools, and workers do not hit dangerous sustained limits.
- **Queues:** backlog and message age do not grow unbounded; drain time meets freshness requirements.
- **Autoscaling:** detection, provisioning, readiness, and scale-in times meet expectations.
- **Recovery:** service returns to baseline after load drops or dependencies recover.
- **Cost/capacity:** replica count, instance types, quotas, and estimated cost stay within budget.

Criteria must match scope: an endpoint might meet throughput while the payment flow fails due to provider timeouts. Evaluate end-to-end transactions as well as each critical dependency.

### SLOs and Error Budgets in Load Tests

If a service has latency or availability SLOs, apply the exact same SLI definitions in the test. For instance, an SLO may require 99% of valid requests to complete under 500 ms over a 30-day window; in the test, specify percentile calculation, denominator, and sampling intervals. Do not claim a 60-minute test proves a 30-day SLO; it only provides evidence for the tested profile and duration.

For tests involving fault injection, predefine acceptable temporary error rates and stop conditions to avoid unintended blast radius.

## 5. Preparing the Test Environment and Data

The test environment must resemble production closely enough on factors that affect results:

- CPU, memory, instance types, node counts, storage classes, and network topology.
- Replica counts, autoscaling rules, quotas, load balancers, and service meshes.
- Database engine, connection configuration, indexes, data volume, and replication mode.
- Cache size, TTL, eviction policy, and hit/miss ratios.
- Message broker, partitions, consumer concurrency, and retention.
- Timeouts, retries, rate limits, circuit breakers, and connection pools.
- Application versions, runtimes, agents, sidecars, and observability setup.

If staging is smaller than production, results can still expose bottlenecks, though they cannot be scaled linearly if architecture, quotas, or dependencies differ. Record differences and conclusion limits. Some external dependencies prohibit high load; use sandboxes, mocks with realistic latency/throughput models, or coordinate with the vendor.

### Generating and Cleaning Test Data

Data must be large enough to prevent all requests from hitting caches or fitting in a tiny memory working set. Define procedures to seed, reset, and clean up data post-test. For write flows, use isolated IDs, idempotency keys, and non-production environments unable to trigger real transactions. Never allow tests to send real emails, SMS, payments, or webhooks to actual users.

## 6. Load Generation Tools and Test Control

Load generators must have enough capacity so they never become the bottleneck. If a generator runs on one weak host or a small network interface, results reflect generator limits rather than the service.

Before running, verify:

- Generators have ample CPU, memory, network bandwidth, and sockets/ports.
- Load is distributed across enough hosts or regions when simulating distributed traffic.
- System clocks are synchronized to correlate traces and logs.
- Tools measure latency without coordinated omission.
- Results can be exported by percentile, status code, endpoint, and time.
- Load can be aborted immediately if safety thresholds are breached.
- Traffic is not generated from a single IP or tenant if that trips unrealistic rate limits.

For systems requiring open workload measurement, choose a tool capable of maintaining arrival rates independent of response times. Record tool version, scripts, data seeds, parameters, and results for future comparisons.

## 7. Monitoring Metrics During Execution

Do not watch CPU alone. A service can have low CPU yet fail to accept requests due to exhausted connections, ephemeral port exhaustion, database locks, or full queues.

| Layer | Metrics to Monitor | Warning Signs |
|---|---|---|
| User/API | Request rate, p50/p95/p99, success rate, timeouts, status codes | Rising latency, error spikes, or specific endpoint degradation |
| Runtime | CPU, heap, GC pauses, memory, threads, event-loop lag | CPU saturation, prolonged GC, exhausted thread pools, or steadily rising memory |
| Network | Throughput, packet loss, retransmissions, connection resets, NAT/conntrack | Rising retransmissions, port exhaustion, drops, or flaky connections |
| Database | Active connections, pool wait, query latency, locks, IOPS, replication lag | Pool exhaustion, lock contention, storage saturation |
| Cache | Hit ratio, evictions, latency, memory, hot keys | Rising cache misses, continuous evictions, or hot partitions |
| Messaging | Queue depth, consumer lag, oldest message age, DLQ | Backlog growing faster than processing rate |
| Platform | Pending/restarting pods, node pressure, quotas, autoscaling events | Unable to scale, insufficient nodes, or hitting quotas |
| Business | Completed transactions, duplicates, abandoned flows, freshness | High technical throughput with wrong or missing business outcomes |

Align dashboards to the same timeline and test profile. Mark timestamps for warm-up, ramp-up, peak, spike, ramp-down, and fault injection to correlate metric shifts with test actions.

## 8. Reading Saturation and Locating Bottlenecks

A bottleneck is the component limiting throughput or driving up latency as load rises. Common symptoms:

- Near-saturated CPU and growing run queue: insufficient compute or CPU-heavy processing.
- Steadily rising memory, GC pauses, or OOMs: leaks, unbounded caches, or working set exceeding resources.
- Rising connection pool wait: pool too small, connections held too long, or database unable to keep up.
- Rising database query latency/locks/IOPS: queries, indexes, transactions, or storage are the limit.
- Network throughput ceiling, retransmissions, or drops: link, NAT, load balancer, or interface issues.
- Rising queue depth and prolonged consumer lag: slow downstream processing or low consumer concurrency.
- Autoscaling failing to add replicas: insensitive metrics, long cooldowns, quotas, or insufficient node capacity.

Never add replicas immediately upon seeing high CPU without identifying the bottleneck. If the database is the constraint, adding API instances can drive up connections and queries, accelerating degradation. Analyze critical paths and dependency saturation before making changes.

### Capacity Headroom

Headroom is spare capacity remaining after serving current load. Teams can calculate utilization by resource or throughput. For instance, if a cluster has verified capacity of 1,200 requests/second and forecast peak load is 900 requests/second, theoretical headroom is 300 requests/second, or 25% of total capacity. However, this figure is valid only if 1,200 requests/second meets latency/error criteria and all dependencies have sufficient capacity.

Evaluate headroom under:

- Forecast peak load.
- Forecast peak load plus projected growth.
- Loss of one node or one AZ if the architecture commits to tolerating it.
- Concurrent background jobs or backups.
- Slow dependencies causing requests to hold resources longer.

## 9. Evaluating Autoscaling and Burst Recovery

Autoscaling does not react instantaneously. A system may experience a capacity deficit while metrics cross thresholds, controllers decide to scale, nodes provision, and pods become Ready.

Measure each phase:

1. Time from load increase until metric detection.
2. Time for the controller to make a scaling decision.
3. Time to provision new nodes or capacity.
4. Time to schedule, pull images, start processes, and pass readiness probes.
5. Time for load balancers to begin routing traffic to new replicas.
6. Scale-in time after load drops and its impact on queues/connections.

If a spike is shorter than scale-out time, the service needs enough baseline capacity, queueing, or rate limiting to absorb the burst. Never assume autoscaling will rescue every spike.

For asynchronous workloads, queues can temporarily absorb traffic, provided capacity, retention, consumer speed, and drain time are sized. If arrival rate is \(\lambda_{in}\) and processing rate is \(\lambda_{out}\), backlog grows whenever \(\lambda_{in} > \lambda_{out}\). After a burst ends, drain time depends on spare capacity above the baseline arrival rate. If consumers barely keep up with baseline load, the backlog may never drain.

## 10. Testing Degradation and Dependencies

Readiness load tests should test critical dependencies rather than testing APIs only when everything is healthy. Controlled scenarios include:

- A database query running slower than baseline.
- Cache hit ratio dropping or cache temporarily unavailable.
- Message consumers processing slowly.
- External API experiencing high latency or rate limiting.
- One node/replica removed during peak load.
- One AZ losing capacity if the architecture requires AZ fault tolerance.

Observe whether timeouts, retries, circuit breakers, bulkheads, queues, and fallbacks contain the blast radius. Check both core and auxiliary functions. When a dependency fails, the service may need to shed secondary features rather than trying to continue every flow and crashing the entire system.

These experiments require planning, scope, and stop criteria. Never generate heavy load against third-party APIs or production without approval, sandboxes, or proper coordination.

## 11. Load Testing Workflow

A repeatable workflow includes:

```mermaid
flowchart TD
    A[Define SLOs and questions to verify] --> B[Model workload and load profiles]
    B --> C[Prepare environment, data, and generators]
    C --> D[Validate scripts and small baseline]
    D --> E[Run normal load]
    E --> F[Run peak load]
    F --> G[Run spike and degradation scenarios]
    G --> H[Analyze latency, errors, saturation, and capacity]
    H --> I{Meets criteria?}
    I -->|No| J[Identify bottlenecks and create action items]
    J --> K[Tune and re-run affected profiles]
    K --> H
    I -->|Yes| L[Record results, limits, and ORR evidence]
```

### Preparation

Document objectives, scope, profiles, data, application version, infrastructure config, dependencies, and pass/fail criteria. Designate observers, who holds abort authority, and communication channels.

### Generator Verification and Baseline

Run a light load to verify scripts, data, authentication, metrics, and logs work. Ensure generators do not hit limits before the service. Record zero-load and low-load baselines.

### Executing Each Profile

Run normal, peak, and spike tests per defined profiles. Between runs, allow the system to return to a sufficiently stable state or note if continuous state must be preserved. Avoid changing multiple parameters at once, as it obscures which change altered the outcome.

### Analysis and Targeted Iteration

Compare results against criteria, pinpoint bottlenecks, and alter a single group of factors with a clear hypothesis. After changes, re-run affected profiles and flows at risk of regression. Save both before and after results so reviewers see the impact.

## 12. Load Testing Safety

Load testing can cause real damage if aimed at the wrong environment or dependencies. Before running:

- Confirm endpoints, accounts, namespaces, regions, and data belong to the test environment.
- Use sandboxes or mocks for payments, email, SMS, webhooks, and external services.
- Set traffic caps, concurrency limits, durations, and automatic abort thresholds.
- Notify operations teams and relevant dependency owners.
- Check quotas, cloud costs, log ingestion, and load generator limits.
- Prepare a clean way to stop generators and clean up test data/artifacts.
- Never use personal data or production secrets in scripts and reports.

If testing in production is permitted by the organization, prepare a dedicated plan covering canary scope or test tenants, timing, live monitoring, stop conditions, and accountable owners. Never assume a staging test substitutes for all production checks.

## 13. Example: Pre-Campaign Evaluation of an Order API

An Order API currently receives normal load of 300 requests/second. Campaign forecasts indicate load may reach 900 requests/second for 90 minutes and potentially spike to 1,500 requests/second for 3 minutes when sales open.

The team constructs a workload matching product browse, search, login, order creation, and payment ratios. Write requests use isolated test data, idempotency keys, and a payment sandbox. Generators are distributed across multiple hosts to avoid becoming a bottleneck.

Normal load yields 180 ms p95, low error rate, and stable queues. At peak load, p95 rises to 320 ms—still below the 400 ms threshold—while database connection utilization reaches 75% with remaining headroom. During the spike, p99 exceeds 1 second and connection pools hit limits before autoscaling provisions replicas. Payment queues grow rapidly, and consumers drain the backlog slowly after the burst subsides.

Investigation reveals connection pool limits were set too low relative to new replicas and consumer concurrency did not scale with backlog. The team adjusts pool limits based on database capacity, caps total connections, refines autoscaling metrics, and adds an oldest-message-age alert. After changes, they re-run the spike profile and peak test to ensure improvements do not overload the database.

In the ORR, the team presents workload assumptions, test profiles, before/after results, p95/p99, error rates, database saturation, autoscaling delay, queue drain time, and untested limits. If spikes still exceed thresholds yet rate limiting and queuing are accepted by the business, degradation conditions must be documented and signed off by an authorized approver before go-live.

## 14. Reporting Results and Evidence for the ORR

A load test report should enable others to reproduce and evaluate conclusions. At minimum, include:

| Section | Information to Store |
|---|---|
| Objectives | Questions tested, SLIs/SLOs, and pass/fail criteria |
| Workload | Transaction mix, payloads, data, arrival rate, concurrency, and think time |
| Profiles | Normal/peak/spike load, ramp-up, hold, ramp-down, and duration |
| Environment | Application version, config, instances, nodes, quotas, database, and topology |
| Generator | Tool, version, host count, scripts, seeds, and generator limits |
| Results | Throughput, p50/p95/p99, error rates, saturation, queue age, and autoscaling events |
| Analysis | Bottlenecks, root causes, impacts, assumptions, and conclusion limits |
| Actions | Changes, owners, deadlines, re-test results, and residual risks |
| Operations | Dashboards, alerts, runbooks, stop conditions, and capacity plan |

Charts must include units, time ranges, and profile markers. Reports should not simply state "test passed"; state tested load levels, hold durations, which criteria passed, which failed, and what was not tested.

### Pre-Go-Live Review Questions

- Does the workload represent production journeys, transaction ratios, payloads, and data?
- Do normal, peak, and spike loads have distinct profiles with clear arrival rates and ramp speeds?
- Do load generators have sufficient capacity and avoid coordinated omission?
- Do p95/p99, error rates, and throughput meet agreed SLOs/criteria?
- Do databases, caches, brokers, networks, connection pools, and quotas have headroom?
- Is autoscaling fast enough; does the system have baseline capacity to survive scale-out lag?
- Do queues have appropriate bounds, retention, and post-burst drain times?
- When dependencies slow down or partial infrastructure fails, does the service protect core functionality?
- Are alerts, runbooks, and stop/rollback conditions grounded in test results?
- Do remaining assumptions, limits, and residual risks have owners and sign-off?

## 15. Common Mistakes

- **Running only one load level:** leaves the team blind to how the service reacts to peaks or spikes.
- **Scaling virtual users and treating them as requests/second:** request rates also depend on think time, call counts, and the load model.
- **Using a closed model for every scenario:** send rates automatically slow down when the system slows, masking overload.
- **Measuring only average latency:** tail latency can exceed timeouts even while averages look fine.
- **Testing a single simple endpoint:** misses critical paths, databases, caches, and business dependencies.
- **Using overly small test datasets:** cache hits or working sets fail to match production, yielding falsely optimistic results.
- **Letting the generator become the bottleneck:** tool limits get mistaken for service limits.
- **Assuming instantaneous autoscaling:** systems need time to detect, provision, start, and pass readiness.
- **Watching only CPU:** databases, connections, NAT, IOPS, or queues may be the bottleneck.
- **Treating a passing test as proving long-term SLO compliance:** a single test proves behavior only for the profile and duration executed.
- **Not checking post-spike recovery:** backlogs and connections may fail to recover even after traffic drops.
- **Failing to record configs and scripts:** results cannot be reproduced or compared after changes.

## 16. Pre-Go-Live Load Testing Checklist

1. Are SLOs, criticality, traffic forecasts, and pass/fail criteria confirmed?
2. Does the workload have representative transaction mixes, payloads, data, and dependencies?
3. Are there separate profiles for normal, peak, and spike loads with arrival rates, ramp-up, hold, and ramp-down?
4. Is the open/closed model appropriate; does the tool avoid coordinated omission?
5. Are generators, environments, and data sufficient, safe, and close to production on critical factors?
6. Have throughput, p50/p95/p99, error rates, business success, and saturation been measured?
7. Do databases, caches, brokers, networks, connection pools, quotas, and downstream systems have headroom?
8. Have autoscaling delay, scale-in, queue backlog, and drain time been verified?
9. Have slow-dependency or partial capacity-loss scenarios been tested within safe bounds?
10. Are dashboards, alerts, runbooks, and stop/rollback conditions aligned with results?
11. Does the report preserve scripts, profiles, versions, configs, data, results, and limits?
12. Do remaining bottlenecks and residual risks have owners, deadlines, and proper acceptance decisions?

Testing normal, peak, and spike loads reveals how a service behaves under differing traffic conditions. When workloads are evidence-based, criteria are set upfront, and results are checked against SLIs/SLOs and dependency saturation, the ORR can evaluate production capacity using concrete proof and pinpoint limits to address before go-live.
