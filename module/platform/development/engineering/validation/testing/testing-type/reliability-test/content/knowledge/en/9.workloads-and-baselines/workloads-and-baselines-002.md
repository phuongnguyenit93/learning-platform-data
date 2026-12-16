# Distinguishing Normal, Peak, and Near-Limit Load Levels

A service may run stably under typical traffic yet begin experiencing rising latency as traffic reaches peak hours. When load approaches processing limits, queues can accumulate, connection pools can exhaust, autoscaling may fail to keep pace, or a dependency can become a bottleneck. If a team only tests at an average load level, the results do not reveal how the system will respond when demand surges or when redundant components must absorb additional traffic.

Designing workloads for reliability testing requires distinguishing at least three regions: **normal load**, **peak load**, and **near-limit load**. Each region answers a different question. Normal load establishes a baseline and detects regressions in day-to-day operations; peak load verifies that the service meets high yet predictable demand; near-limit load helps identify saturation points, safety margins, and how the system degrades as processing capacity nears exhaustion.

This lesson belongs to the **Workloads and Baselines** chapter of the **Reliability Testing** module. Its goal is to construct representative load profiles, define boundaries between load levels, measure capacity and headroom, and use those levels to design comparable and repeatable reliability scenarios.

## 1. What Is a Workload and What Should Be Described?

A workload is the set of activities a system must handle over a period of time. It is not merely a requests-per-second count. A realistic workload also encompasses operation types, read/write ratios, payload sizes, concurrent users, arrival time distributions, session durations, accessed data, and called dependencies.

A workload profile should record at least:

- **Arrival rate:** the rate at which requests or transactions arrive at the system, e.g., requests/second (RPS).
- **Concurrency:** the number of requests or sessions active simultaneously.
- **Throughput:** the number of requests/transactions the system completes per unit of time.
- **Operation mix:** the ratio of operation types, e.g., 70% reads, 20% updates, and 10% creates.
- **Payload/data shape:** request and response sizes, record counts, and data distribution.
- **User behavior:** think time, number of steps in a journey, client retries, and session duration.
- **Temporal pattern:** steady, ramping, bursty, hourly, daily, or seasonal.
- **Dependency profile:** call rates to databases, caches, queues, external APIs, and other services.
- **Duration:** ramp-up time, steady-state window, soak period, and ramp-down time.
- **Environment:** version, topology, quotas, autoscaling configuration, and resource limits.

Two tests both running at 1,000 RPS can still generate vastly different pressure. One might only read from cache with small payloads; the other writes to a database, publishes messages, calls a payment provider, and runs multiple queries. Therefore, RPS must always be paired with operation mix and user behavior.

### 1.1. Distinguishing Arrival Rate, Concurrency, and Throughput

Three quantities are often used interchangeably:

- **Arrival rate** is the rate at which work arrives.
- **Concurrency** is the number of tasks being processed or waiting at the same point in time.
- **Throughput** is the rate at which work completes.

When a system is stable and has no continuously growing backlog, Little's Law describes the average relationship:

\[
L = \lambda W
\]

Where \(L\) is the average number of requests in the system, \(\lambda\) is the average arrival rate, and \(W\) is the average time a request spends in the system. This relationship is useful for understanding why rising latency pushes concurrency up even when the arrival rate remains constant.

For example, if a system receives 200 requests/second and average processing time is 0.5 seconds, the average number of requests in the system is approximately 100. If latency rises to 2 seconds while the arrival rate remains 200 requests/second, average concurrency can rise to around 400. When connection pools or thread pools are bounded, accumulated load can cause saturation.

In an overloaded system, throughput may stop rising with arrival rate. Requests arrive faster than they can finish, queues grow, latency lengthens, and timeouts/retries can worsen the situation. Consequently, arrival rate, completion rate, and backlog must all be observed together.

## 2. Normal Load

Normal load describes the demand commonly seen in day-to-day operations. It serves as the reference point for understanding how the system behaves under standard conditions and for detecting regressions against the baseline.

Do not define normal load solely by a single average RPS figure. Load can vary by hour, day of the week, customer type, campaign, geographic region, and usage behavior. A normal profile may include:

- Low load during off-peak hours.
- Moderate load during most operating hours.
- Short-term fluctuations driven by user behavior.
- Common read/write ratios and business journeys.
- Background jobs or scheduled tasks running during the day.

### 2.1. How to Determine Normal Load

The best source is production telemetry aggregated and processed in compliance with data policies. Examine representative windows across multiple days or weeks, including:

- RPS or transaction rates by minute and by hour.
- Number of concurrent users/sessions.
- Endpoint distributions and operation mix.
- Latency p50/p95/p99 and error rates.
- Queue depth, consumer lag, and worker throughput.
- CPU, memory, disk I/O, network, and connection pools.
- Periodic jobs that may overlap with user traffic.

The median across representative windows can serve as a reference point, but natural distributions and fluctuations must be preserved. Using a single scalar value easily overlooks normal hours that carry higher-than-median load.

### 2.2. Role of Normal Load in Reliability Testing

Normal load is useful for:

- Establishing a baseline before fault injection.
- Comparing performance before and after deployment.
- Running soak tests and detecting cumulative issues.
- Verifying whether dependency timeouts or process failures affect routine functionality.
- Detecting memory leaks, connection leaks, or gradually growing queues.
- Verifying whether recovery truly returns the system to its initial state.

For instance, if a service operates stably at normal load yet memory climbs steadily over 6 hours, a soak test will expose a problem that a short load test would miss.

## 3. Peak Load

Peak load describes the high level of demand the system is expected to serve during normal operations or during a known planned event. A peak can last for hours, days, or an entire campaign; it can also rise rapidly over a short span.

Distinguish between **peak sustained load** and **spike/burst load**:

- **Peak sustained load:** high load maintained long enough to evaluate capacity, autoscaling, queues, and resources.
- **Spike/burst load:** a sudden surge over a short duration, used to test fluctuation absorption and system responsiveness.

A system might sustain 2,000 RPS for 30 minutes yet still fail when ramping from 300 to 2,000 RPS in a few seconds. Conversely, a system might absorb a short burst using queues yet fail to sustain a prolonged peak because workers or databases gradually saturate.

### 3.1. How to Determine Peak Load

Peak load should be grounded in plausible demand and forecast ranges. Data sources may include:

- Historical traffic peaks over time.
- Seasonal events, holidays, or marketing campaigns.
- User and transaction growth forecasts.
- Market expansion or partner integration plans.
- Load generated by batch jobs, reports, or data synchronization.
- Time-concentrated behaviors such as flash sales or order cutoffs.

State clearly whether the chosen peak is a historical high, forecast, SLO target, or design level. Do not mechanically sum independent peaks if they cannot occur simultaneously; conversely, do not omit background activities that may coincide with peak hours.

### 3.2. What to Verify at Peak Load

- Do success rates and latency remain within SLOs?
- Does completed throughput keep pace with the arrival rate?
- Are queue depth and consumer lag stable, or growing continuously?
- Does autoscaling detect demand and add capacity in time?
- Do databases, caches, networks, and external APIs have sufficient capacity?
- Does a slow dependency drag down the entire service?
- Do retries, timeouts, and circuit breakers stay bounded?
- After the peak ends, is the backlog drained and do resources return to baseline?

Peak load must last long enough to expose slow-developing issues. A 30-second traffic spike does not prove a database can sustain capacity for an hour.

## 4. Near-Limit Load

Near-limit load is a load level chosen to bring the system close to saturation or observed capacity limits while remaining within controlled test boundaries. The goal is to find the **capacity boundary**: the region where latency, error rates, backlog, or resource usage begin climbing rapidly and the system can no longer meet its stated targets.

Near-limit is not necessarily typical production load. It is a test level used to understand headroom, identify degradation points, and inspect how the system protects critical functions when demand approaches processing capacity.

Distinguish between:

- **Peak:** high demand expected or required during real-world operations.
- **Near-limit:** test load selected close to the system's sustainable limit.
- **Overload:** load exceeding processing capacity, causing backlog growth, rejected requests, or SLI violations.
- **Stress test:** a method of increasing load or applying pressure beyond design limits to discover boundaries and degradation behavior.

A peak load can be well below near-limit if the system has substantial headroom. If peak load is already close to the limit, that indicates a thin capacity margin and warrants evaluating risks around scaling, failover, and traffic fluctuations.

### 4.1. Finding the Saturation Point

Do not define near-limit simply by watching CPU reach 90%. A system may become bottlenecked earlier by:

- Database connection pools or connection limits.
- Lock contention or transaction duration.
- Queue consumer throughput.
- Thread pools, worker pools, or file descriptors.
- Network bandwidth, packet rates, or connection tracking.
- Rate limits or quotas of external services.
- Storage IOPS or latency.
- Memory pressure, garbage collection, or cache eviction.
- Autoscaling limits, quotas, and instance startup times.

Increase load step by step and simultaneously monitor:

1. Arrival rate and completed throughput.
2. Latency p50/p95/p99.
3. Error rates, timeouts, and retries.
4. Queue depth, consumer lag, and backlog age.
5. CPU, memory, network, disk, and pool utilization.
6. Autoscaling events and capacity provisioning time.
7. Business journey SLIs/SLOs.

Saturation typically manifests when throughput stops increasing proportionally with arrival rate while latency and backlog climb rapidly. Some systems hit hard thresholds such as connection limits; others degrade gradually. Identify saturation using multiple signals rather than relying on a single metric.

### 4.2. Determining Sustainable Limits

**Maximum sustainable throughput** is the highest throughput the system can maintain over a defined measurement window while still meeting latency, error rate, data integrity, and backlog criteria.

This is not necessarily the highest throughput ever achieved for a few seconds. A system might handle 5,000 RPS for 10 seconds yet only sustain 3,000 RPS for 30 minutes without breaching SLOs. In that case, sustainable capacity must be based on the longer window and steady-state conditions.

When probing limits, define in advance:
- Steady-state window.
- Acceptable latency and error rate thresholds.
- Whether backlog may grow temporarily and how quickly it must drain.
- Maximum resource utilization.
- Acceptable rejection or degraded-mode behavior.
- Safe stop conditions.

## 5. Comparing the Three Load Levels

| Criterion | Normal | Peak | Near-Limit |
|---|---|---|---|
| Purpose | Baseline and day-to-day behavior | Verify handling of expected high demand | Find saturation, capacity boundary, and headroom |
| Load selection source | Representative telemetry | Historical peak or forecast | Controlled ramp based on observed capacity |
| Intensity | Common | High yet expected | Approaching sustainable limits |
| Duration | Representative window or long-term | Long enough to sustain expected peak | Stepped load increments and stabilization windows |
| Focus signals | Baseline, drift, resource trends | SLO, autoscaling, queues, and dependencies | Saturation, latency cliff, errors, backlog |
| Expected outcome | Stable and repeatable behavior | Meets peak targets | Identifies degradation point and protective behavior |
| Primary risk | Non-representative baseline | Insufficient capacity when demand rises | Out-of-scope impact or prolonged overload |

The three levels are not three fixed numbers for every system. They are three operational/testing regions defined from the service's data, objectives, and capacity.

## 6. Building Realistic Workload Profiles

A good profile must describe both load intensity and shape. Example for an order service:

| Attribute | Normal Load | Peak Load | Near-Limit |
|---|---:|---:|---:|
| Arrival rate | 400 RPS | 1,200 RPS | Stepped increase toward saturation |
| Concurrent sessions | 600 | 1,800 | Increases as latency responds |
| Read/write mix | 80/20 | 75/25 | Keep representative mix or isolate individual bottlenecks |
| Steady-state duration | 30 minutes | 45 minutes | 10–15 minutes per step, per stability conditions |
| Objective | Baseline | Meet SLO at peak | Find knee and sustainable limit |

These numbers only illustrate how to describe a profile; obtain actual service metrics before use. Do not treat fixed concurrency as equivalent to a fixed RPS, because processing times can change when the system becomes overloaded.

### 6.1. Keeping the Operation Mix Representative

If production traffic comprises multiple journey types, the test workload must reproduce meaningful proportions. For example:

- 55% product lookup.
- 20% cart view.
- 15% order creation or update.
- 10% payment status check.

Running only a lightweight read endpoint does not represent load involving heavy writes, locks, and messages. Conversely, if the goal is to isolate a database write bottleneck, a specialized workload can be used, provided it is documented as a diagnostic profile rather than the overall traffic mix.

### 6.2. Maintaining Appropriate Data Shape and Locality

Even the same operation mix can produce different load if the data is not representative. Examine table sizes, key distributions, cache hit ratios, records per query, tenant skew, and concurrent transaction counts.

A test using only a few hot IDs can produce an artificially high cache hit rate. A test using completely uniform random data can cause more cache misses than production. Choose data and locality matching the test objective, while avoiding sensitive data outside policy.

## 7. Quantifying Headroom and Capacity Margin

Headroom is the remaining spare capacity relative to current demand or usage. It helps evaluate whether the system can absorb traffic increases, incidents, or failovers.

A simple way to express it once sustainable capacity is determined:

\[
Headroom = \frac{C-L}{C}\times 100\%
\]

Where \(C\) is sustainable capacity in the same unit and under the same conditions, and \(L\) is the current or target load.

For example, if sustainable capacity is 2,000 RPS and expected peak is 1,400 RPS:

\[
Headroom = \frac{2000-1400}{2000}\times100\%=30\%
\]

This means the peak uses about 70% of sustainable capacity under the measured profile. However, capacity is only meaningful if operation mix, topology, dependencies, duration, and SLOs remain equivalent. Do not infer RPS headroom from CPU capacity unless a measured relationship exists.

### 7.1. Post-Failover Headroom

An active-active system may have adequate capacity when all replicas are running yet lack capacity when a zone or node is lost. At that point, traffic shifts to the remaining replicas.

For example:
- Normally, three zones split 1,200 RPS evenly, each handling roughly 400 RPS.
- When one zone fails, the remaining two zones must handle roughly 600 RPS each.
- If each zone only has a sustainable capacity of 550 RPS, the system can exceed its limit after failover even though total pre-incident capacity was sufficient.

Therefore, capacity planning must test normal, peak, and degraded/failover states. Headroom must be calculated per failure scenario, not solely for the entire healthy cluster.

## 8. Choosing the Right Load Generation Model

There are two common load generation models:

- **Closed workload model:** the number of concurrent users or workers is held nearly fixed; each session sends the next request after the previous operation finishes or after think time.
- **Open workload model:** requests arrive according to a predetermined arrival rate, without automatically slowing down merely because responses slow down.

A closed model is appropriate when simulating a set of concurrent users. However, when the system slows down, the number of new requests can drop automatically because sessions are waiting. This sometimes masks overload.

An open model is useful for maintaining an arrival rate like external demand and observing queues/backlogs when the system cannot keep up. However, if the generator is unthrottled, load can accumulate too rapidly and impact the test environment.

Choose the model based on real behavior and the test question. Both can be used in separate experiments to see how the system responds to concurrency versus arrival rate.

## 9. Designing Ramp-Up, Steady-State, and Ramp-Down

A test should not jump straight to the target load without verifying that the generator and system are ready.

- **Ramp-up:** gradually increase load to the target level. This helps observe where degradation begins and gives autoscalers time to react if that behavior is under test.
- **Steady-state:** hold load at the target level long enough to observe stability, queues, and resource trends.
- **Ramp-down:** reduce load in a controlled manner and observe whether backlog, retries, connections, and resources return to baseline.

For near-limit testing, step up load incrementally rather than surging abruptly to uncontrolled levels. Each step needs a stabilization period and stop conditions. If latency or error rates breach guardrails, do not keep pushing load merely to chase a maximum number.

## 10. Measuring at Each Load Level

Metrics must map to user journeys and individual dependencies:

| Category | Metrics | What to Observe |
|---|---|---|
| Demand | Arrival rate, concurrency, session count | Is the generator producing the intended profile? |
| Output | Completed throughput, success rate | Is the system completing work at the arrival rate? |
| Latency | p50, p95, p99, timeouts | At what load level does tail latency rise? |
| Errors | HTTP/application errors, retries, rejected requests | Does the system fail or reject in a controlled way? |
| Queues | Queue depth, consumer lag, oldest message age | Does backlog stabilize and drain after peak? |
| Compute | CPU, memory, GC, thread pools | Which resource saturates first? |
| Data | DB connections, lock waits, replication lag | Does the database become a bottleneck or lose consistency? |
| Network/storage | Bandwidth, packet loss, IOPS, storage latency | Are there infrastructure bottlenecks? |
| Autoscaling | Scale events, time to ready, replica count | Is capacity added in time? |
| Business | Duplicate orders, pending transactions, invariants | Does high load corrupt data or business logic? |

Do not use low CPU to conclude the system has plenty of spare capacity if the database is already saturated or requests are waiting on dependencies. Conversely, high CPU with stable throughput and SLOs may be normal intended behavior. Identify the actual bottleneck using multiple signals.

## 11. Example: Building Three Profiles for an Order Service

Suppose a team has telemetry spanning several weeks and determines:
- Representative normal load is around 400 RPS.
- Expected peak load is around 1,200 RPS during a campaign.
- Through ramp testing, sustainable throughput under SLO is around 1,700 RPS.

The profiles can be designed as follows:

### Normal Load

- Ramp up to 400 RPS.
- Maintain a representative operation mix for 30 minutes.
- Record baseline latency, success rate, resource usage, and queues.
- Repeat as a longer soak if the goal is detecting memory leaks or drift.
- Criteria: SLIs remain within targets and resources show no abnormal growth.

### Peak Load

- Ramp up to 1,200 RPS.
- Sustain for a duration close to the real peak, e.g., 45 minutes.
- Maintain representative business mix and data locality.
- Monitor autoscaling, dependencies, queues, and p95/p99.
- Criteria: critical journeys meet SLOs; backlog does not grow unboundedly and drains after load drops.

### Near-Limit Load

- Start below peak and step up incrementally, e.g., adding 100–150 RPS per step.
- Hold each step long enough for latency, throughput, and queues to show trends.
- Stop when throughput stops rising proportionally, latency exceeds guardrails, or resources approach safety thresholds.
- Record the highest level sustained within SLOs and the point where degradation begins.
- Do not continue pushing load once stop conditions trigger.

If sustainable capacity is measured at 1,700 RPS, headroom at a 1,200 RPS peak is approximately 29.4%. However, if one zone fails and remaining capacity is only 1,100 RPS, the system lacks sufficient headroom for peak in a failover state. That is a critical finding for adjusting replica distribution or capacity plans.

## 12. Using Load Levels in Reliability Testing

The three load levels should be combined with failure modes:

| Failure Mode | Normal | Peak | Near-Limit |
|---|---|---|---|
| Dependency timeout | Measure baseline impact and recovery | Check whether timeouts/retries breach SLOs under high demand | Test retry storms and pool exhaustion when headroom is low |
| Single replica stops | Verify basic failover | Check whether remaining replicas have sufficient capacity | Determine whether failover pushes the system past saturation |
| Database latency rises | Measure background impact | Check queues and connection pools at expected load | Identify bottlenecks and rejection/backpressure mechanisms |
| Queue backlog | Verify normal consumer processing | Check drain speed after peak | Test backlog growth and recovery duration |
| Autoscaling delay | Observe scaling from baseline | Check whether capacity keeps up with peak | Identify quota limits and startup times |
| Network packet loss | Measure request sensitivity | Check retries and dependencies under high load | Test cascading failures and resource protection |

Near-limit testing does not always need to run alongside fault injection. If the goal is isolating a fault's impact, start at normal or peak load to understand behavior. Only combine faults with near-limit load when there is a specific hypothesis, strict guardrails, and an adequately isolated environment. Combining too many conditions simultaneously makes root-cause analysis difficult when a test fails.

## 13. Workload Profile Template

All three load levels can be described in one manifest so runs share consistent definitions:

~~~yaml
service: order-api
profile_version: 1
operation_mix:
  browse: 0.55
  cart_update: 0.20
  create_order: 0.15
  payment_status: 0.10

normal:
  source: representative-production-window
  arrival_rate_rps: 400
  duration_minutes: 30
  ramp_up_minutes: 5
  objective: establish-baseline
  acceptance:
    - critical-journey-slo-met
    - queue-depth-stable

peak:
  source: forecasted-campaign-peak
  arrival_rate_rps: 1200
  duration_minutes: 45
  ramp_up_minutes: 10
  objective: validate-expected-high-demand
  acceptance:
    - critical-journey-slo-met
    - no-unbounded-backlog
    - recovery-to-baseline-after-load

near_limit:
  method: stepped-arrival-rate
  start_rps: 900
  step_rps: 100
  step_duration_minutes: 10
  stop_conditions:
    - latency-p99-exceeds-approved-threshold
    - error-rate-exceeds-safety-threshold
    - sustained-throughput-stops-increasing
    - resource-guardrail-reached
  objective: identify-saturation-knee-and-sustainable-capacity

environment:
  topology: recorded-per-run
  dataset_version: orders-fixture-v3
  generator_model: open-arrival-rate
  run_id_required: true
~~~

Values are illustrative only. Actual profiles must reflect operational data, SLOs, peak durations, and agreed safety limits. Do not use this sample profile as a default load for other environments.

## 14. Common Mistakes

- **Equating normal with average:** averages can hide frequent higher-load periods or heavy journeys.
- **Treating peak as burst:** sustained peaks and short spikes place different pressures on autoscaling, queues, and resources.
- **Choosing peak from a single day:** may miss seasonality, campaigns, or batch job schedules.
- **Using RPS as the sole workload description:** operation mix, payload, concurrency, and dependencies drive most real pressure.
- **Treating near-limit as a fixed CPU percentage:** the bottleneck may lie in databases, networks, queues, memory, or quotas.
- **Using a few seconds of peak throughput as capacity:** sustained capacity must be verified over a steady-state window.
- **Ignoring post-failover load:** a system may have enough capacity when healthy yet lack headroom when a zone or replica fails.
- **Monitoring only infrastructure:** stable CPU/memory does not prove business journeys or data remain correct.
- **Ramping load too quickly:** the generator or environment may overload before the service's true limits are measured.
- **Omitting stop conditions:** near-limit tests can allow backlogs or errors to spread out of scope.
- **Skipping ramp-down checks:** queues and retries may continue causing degradation after load drops.
- **Comparing non-equivalent profiles:** changing datasets, topology, or operation mix invalidates direct comparisons across runs.

## 15. Checklist for Designing Normal, Peak, and Near-Limit Workloads

- [ ] Normal load is determined from representative operational windows, not just a single average.
- [ ] Peak load has a clear source: historical data, forecast, campaign, or design requirement.
- [ ] Sustained peak and spike/burst are distinguished.
- [ ] Near-limit is defined by capacity and SLOs, not CPU utilization alone.
- [ ] Arrival rate, concurrency, throughput, and backlog are defined separately.
- [ ] Operation mix, payloads, data shape, and dependency profiles are representative.
- [ ] Ramp-up, steady-state, duration, and ramp-down are specified.
- [ ] SLIs/SLOs and pass criteria are documented for each profile.
- [ ] Metrics cover latency, errors, queues, resources, and business invariants.
- [ ] Sustainable capacity is measured over a sufficiently long window.
- [ ] Headroom is calculated under the same workload profile and topology conditions.
- [ ] Post-failover capacity or loss of a failure domain is accounted for.
- [ ] Near-limit tests have pre-agreed guardrails and stop conditions.
- [ ] Every run records version, configuration, topology, data, and Run ID.
- [ ] After load decreases, backlogs and business journeys return to a stable state.

## 16. Key Takeaways

Normal load describes common demand and establishes a baseline. Peak load describes expected high demand that must be served over a meaningful duration. Near-limit load brings the system close to saturation to locate capacity boundaries, headroom, and degradation modes. Spike/burst is a rapid fluctuation pattern that must be modeled separately when relevant.

A meaningful workload profile must include arrival rate, concurrency, throughput, operation mix, data, dependencies, and duration. Evaluate each level using SLIs/SLOs, queues, latency, errors, resources, and business correctness. When capacity planning, test normal, peak, and degraded/failover states; remaining post-incident capacity determines whether the system truly has enough headroom to keep serving.
