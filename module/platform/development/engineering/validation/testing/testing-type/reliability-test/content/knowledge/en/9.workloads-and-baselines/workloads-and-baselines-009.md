# Documenting Load Conditions When Concluding Fault Tolerance

A reliability test result is meaningful only within its documented load and environmental conditions. Saying "the service kept working when a node failed" does not suffice to prove fault tolerance without knowing how many requests the service was handling, which transaction types made up most of the traffic, whether load was steady or rising, whether data was hot, and what state dependencies were in.

Load places pressure on CPU, memory, connections, queues, data locks, and dependent services. The same fault might cause zero impact at low load yet render the system unavailable near saturation. Conversely, a test described as running at high load where the generator failed to emit enough requests cannot be used to draw conclusions about system capacity. Therefore, document load conditions before, during, and after the fault; verify actual load via appropriate measurement sources; and scope conclusions strictly to the verified conditions.

## 1. Why Load Conditions Are Part of the Conclusion

Fault tolerance depends on the system's state when a failure strikes. When a node goes down, its share of load shifts to remaining nodes. If the cluster is running at low resource utilization, remaining nodes may absorb the extra load. If the cluster is already near its limit, the same incident can trigger growing queues, cascading timeouts, and degraded availability.

A report stating only the fault type and final outcome lacks the context needed for interpretation. At minimum, answer:

- How many requests and what types of requests was the system serving?
- Was load generated at a fixed rate, fixed concurrent users, or a mixed model?
- Did load reach the intended level throughout the entire measurement window?
- What state were data, caches, queues, and dependencies in?
- How long was load sustained before injecting the fault and after removing it?
- During failover, how was the failed component's load redistributed?
- Were metrics consistent across client, gateway, and SUT measurements?

Therefore, conclusions should carry explicit scope, for example: "In staging with 600 requests/second under an open-loop model, a 70% read and 30% write mix, after 20 minutes of steady state, the service maintained its SLO when losing one replica." This conclusion is re-testable. It does not automatically prove the service withstands 1,500 requests/second, write-dominant traffic, or the loss of an entire deployment zone.

## 2. Describing the Workload Across Reproducible Dimensions

A workload is the collection of traffic and work characteristics the system must handle. Never describe a workload solely with a requests per second (RPS) number. Two 500-RPS tests can impose vastly different stress if one mostly hits cache while the other runs heavy write transactions, join queries, or multiple dependency calls.

A workload description should include the following dimensions:

| Dimension | What to Record | Example |
|---|---|---|
| Arrival rate | Target rate and achieved rate over time | 500 requests/second |
| Load model | Open-loop, closed-loop, or hybrid | Open-loop with fixed arrival rate |
| Concurrency | Virtual users, workers, connections, or in-flight requests | 300 concurrent sessions |
| Transaction mix | Proportion of each business type | 70% read, 20% create, 10% update |
| Sizes | Payloads, responses, and size distributions | 2 KB median, 50 KB at p99 |
| Data | Record counts, key distribution, and cache hit ratio | 10 million records, 5% hot keys |
| Load rhythm | Ramp-up, steady state, bursts, ramp-down | 5-minute ramp, 30-minute hold |
| Dependencies | Call rates, latencies, and limits of each dependency | Database, payment API, message broker |
| Duration | Warm-up, measurement window, and recovery period | 10-minute warm-up, 30-minute measurement |
| Load origin | Generator count, network zones, and resource limits | Two generators in same zone as gateway |

Numbers above are examples only. When authoring real scenarios, select values from expected traffic, sanitized production data, or business requirements. When operational data is unavailable, state assumptions clearly and treat the test as exploratory workload modeling rather than claiming it represents real traffic.

### Distinguishing Open-Loop and Closed-Loop Models

With **open-loop**, the generator attempts to send requests on an arrival schedule independent of SUT response times. This model fits when simulating external arrival rates even as the service begins slowing down. When the SUT slows, pending requests can accumulate; measuring that buildup is part of the test.

With **closed-loop**, each virtual user typically sends the next request only after the previous request finishes or after a think time. When the SUT slows, emission rates drop automatically. This can represent interactive session users, yet risks masking degradation if only completed throughput is reported.

The two models answer different questions. Choose according to real load source behavior and state the model clearly in the report. If combining both, document the share and configuration of each group separately.

### Request Rate, Concurrency, and Response Time

Under steady-state conditions, Little's Law provides a sanity check linking in-flight requests, arrival rate, and residence time:

\[
L = \lambda W
\]

Where \(L\) is the average number of requests in the system, \(\lambda\) is the average arrival rate, and \(W\) is the average time a request stays in the system. For example, at 500 requests/second with an average response time of 0.2 seconds, average in-flight requests are roughly 100.

This is an average relationship under stable conditions, not a formula for predicting p99 or safe concurrency bounds. When queues grow continuously or the system is unstable, do not use this calculation to extrapolate maximum capacity.

## 3. Defining Representative and Edge Workloads

A **representative workload** reflects common workflows and scenarios meaningful to users. An **edge workload** tests less frequent conditions that can create heavy stress or surface defects.

Scenarios can be grouped into:

- **Normal load:** typical load levels used to establish baselines.
- **Peak load:** expected high load during normal operations.
- **Burst load:** rapid surge over a short interval, such as after a notification or sync job.
- **Sustained high load:** high load maintained long enough to observe resource buildup and degradation.
- **Overload:** load exceeding processing capacity to test backpressure, rate limiting, admission control, and graceful degradation.
- **Skewed workload:** load concentrated on a specific tenant, partition, hot key, or dataset slice.
- **Dependency-heavy workload:** high share of transactions calling dependencies, testing timeouts, retries, and connection limits.

Running every category in every test round is unnecessary. Select based on risk, then explicitly document which categories were tested and which remained out of scope.

A representative workload must preserve distributions, not merely averages. For instance, a 2 KB average payload may hide a small group of 1 MB requests. Similarly, a 90% average cache hit rate hides a hot partition with a low hit rate. Record percentiles or histograms for sizes, latencies, record counts, and key distributions whenever those traits affect behavior.

## 4. Recording Environment State Before Generating Load

The same workload can yield different outcomes when configurations or environmental states shift. Before each run, record enough detail to compare and reproduce:

- Application version, build ID, runtime settings, and feature flags.
- Node counts, machine types, CPU, memory, container limits, and autoscaling policies.
- Topology, deployment zones, load balancers, service discovery, and network paths.
- Database version, schema, data size, replicas, and replication state.
- Cold vs. warm cache, cache hit ratio, and cache preparation method.
- Consumer counts, partitions, queue depth, and retry settings.
- Dependency states, rate limits, quotas, and baseline latencies.
- Load generator locations, counts, and resources.
- Background tasks, scheduled backups, compaction, batch jobs, or ongoing maintenance.

Distinguish **cold start** from **steady state**. A test starting right after deployment may measure startup overhead, cache loading, and JIT compilation. If the goal is evaluating fault tolerance during steady operations, include a warm-up phase and criteria confirming stability. If cold start itself is a risk under test, design a separate scenario and report it separately.

Test data is also part of the environment. Record row counts, size distributions, duplication levels, hot-data ratios, and generation methods. Use identical snapshots or fixed-seed data generation when comparing runs. If data shifts substantially between two runs, do not attribute the full performance difference to software changes.

## 5. Establishing a Baseline and Confirming System Stability

A baseline is the reference measurement when the system faces no injected faults and runs the selected workload. Baselines separate fault impact from inherent environmental variance.

A basic workflow:

1. Verify configuration, data, dependencies, and generators.
2. Start the workload at low load to confirm paths and transaction accuracy.
3. Ramp up to target rate per planned schedule.
4. Wait for the system to stabilize through warm-up.
5. Capture a sufficiently long baseline window and save metrics at appropriate granularity.
6. Confirm achieved rate, transaction mix, and error rate sit within acceptable margins.
7. Begin fault injection only after entry criteria are met.

Minimum metrics to include:

| Category | Metrics |
|---|---|
| Traffic | Offered/attempted rate, accepted rate, completed throughput, in-flight requests |
| Experience | p50, p95, p99 latency, timeouts, and error rates by type |
| Resources | CPU, memory, heap, GC, disk I/O, network, connection pools |
| Queues | Queue depth, wait time, enqueue/dequeue rates, consumer lag |
| Dependencies | Latency, errors, timeouts, retries, connection usage, and quotas |
| Business | Successful, rejected, duplicate, indeterminate transactions, and data discrepancies |

Never record only averages. Averages conceal subsets of requests with extreme latency. Use percentiles and histograms to inspect distributions. Record errors on both client and server sides to distinguish requests that never reached the system from requests processed with lost replies.

### Steady-State Confirmation Criteria

Steady state can be defined by criteria such as achieved rate staying within target bounds, latency showing no continuous upward drift, queue depth remaining flat, resources not creeping toward limits, and background error rates staying within thresholds. Criteria must match the architecture and test goal.

Do not rely solely on a fixed elapsed time. A system may take longer to warm caches or drain initial backlog. If the system fails to stabilize by the end of warm-up, document its state and investigate before starting primary measurements.

## 6. Verifying Actual Load from Multiple Sources

Target rate is the configured rate. Offered rate is the rate of requests generated or scheduled. Achieved rate describes the rate the generator actually emits. Accepted rate is the rate admitted by the entry point or SUT. Completed throughput is the rate of completed transactions. These quantities can differ and must be named distinctly in reports.

For example: a generator configured at 800 RPS actually sends 790 RPS, the gateway receives 785 RPS, and the SUT completes 610 RPS while queue depth grows. In that case, you cannot report that the system completed 800 RPS. The gap may reflect processing limits, network errors, timeouts, or queued requests; use complementary signals to pinpoint why.

Reconcile at least three perspectives:

- **Generator:** scheduled, sent, timed-out, completed requests, and generator resources.
- **Gateway/edge:** requests arriving at entry points, status codes, processing duration, and connection counts.
- **SUT and dependencies:** processed requests, queue depth, internal errors, connection usage, and business transactions.

Synchronize clocks across sources and attach run IDs/correlation IDs to sampled requests. If figures diverge, document the gap and investigate before concluding. Never use scheduled request counts as proof the SUT received the full load.

### Avoiding Coordinated Omission

In some closed-loop tools, when the SUT responds slowly, the generator sends fewer requests. Requests that should have arrived while the system slowed down are never generated, making latency histograms look better than what an independent arrival source would experience. This phenomenon is commonly known as coordinated omission.

To reduce misinterpretation:

- Choose a load model matching the actual request source behavior.
- If simulating a fixed arrival rate, use open-loop or an independent schedule generator.
- Record latency from scheduled arrival time (if supported by the tool) alongside actual latency from send time.
- Report target, achieved, and completed rates separately.
- Explicitly note whether the tool compensates for intervals where no requests were created.

No single model fits every service. Clearly document how the tool measures latency and its measurement limitations.

## 7. Designing Workloads for Specific Reliability Test Types

Each test type requires tailored workloads and measurement windows. Load conditions must align with the hypothesis being tested.

| Test Type | Load Setup | What to Verify |
|---|---|---|
| Soak test | Hold representative workload steady for extended duration | Resources, queues, and latency do not degrade over time |
| Fault injection | Hold steady load before and during a selected fault | Fault impact under comparable load conditions |
| Dependency failure | Select transaction ratios that actually call the dependency | Timeouts, retries, and circuit breakers do not amplify load |
| Overload | Step load up past saturation point | Limiting mechanisms and controlled degradation |
| Failover | Map load distribution across topology pre-fault, then track load shifting to survivors | Spare capacity, switchover duration, and queue behavior |
| Recovery/restore | Run controlled verification flows post-recovery | SLIs, data correctness, and time to restore serving criteria |

For fault injection, hold the workload steady beforehand to establish a fresh baseline close to test time. When possible, change only one factor: fault type or load level. Increasing load and dropping a node simultaneously may test compound scenarios, yet makes root-cause attribution difficult. Test factors individually first before combining them when objectives require it.

For failover, record load before and after switchover. If a node in an N-node cluster carries a roughly even share, losing it shifts load to remaining nodes. However, never assume uniform distribution: session affinity, sharding, partitions, cache locality, and routing policies can concentrate load onto specific nodes. Measure per node and per partition to see how load actually redistributes.

For soak tests, capture load and data across background job cycles. A long run that skips backup, compaction, rotation, or scheduled-job windows may miss major risks. Choose duration based on operational cycles and hypotheses under test.

## 8. Documenting Load Conditions When Testing Failover and Spare Capacity

Spare capacity (redundancy headroom) is the ability of remaining components to handle work after a component fails. Counting replicas alone does not prove spare capacity. You need current load, safe per-node capacity, and post-switchover distribution.

Before testing, determine:

- Total load and distribution across nodes, zones, shards, or partitions.
- CPU, memory, connection, and queue utilization per component.
- Safe processing capacity measured under equivalent conditions.
- Routing policies, sticky sessions, replica promotion, and autoscaling.
- Shared dependency limits such as database connections, API quotas, and network bandwidth.
- Non-generator background load competing for resources.

During and after failover, log when the node failed, when it was detected, when it stopped receiving load, when traffic shifted, and when SLIs returned to thresholds. Simultaneously monitor load on surviving nodes, connection counts, queue depth, retries, and errors. If backup nodes run yet saturate rapidly, failover may finish at the routing layer while failing service objectives.

Pass criteria might require: target workload keeps generating and reaching the gateway; success rate, latency, and data remain within limits; surviving nodes avoid sustained safety-limit breaches; queues do not grow unboundedly; service restores serving criteria within RTO. Specific thresholds must come from SLOs, capacity models, and service requirements.

## 9. Separating Test Load from Background Load

In shared environments, the SUT may receive traffic outside the test: background tasks, other users, cron jobs, backups, data syncs, or parallel test teams. Recording only generator traffic can underestimate total system pressure.

Record:

- Test traffic tagged by run ID.
- Total ingress at the gateway or load balancer.
- Background load by service, tenant, or source group where possible.
- Scheduled jobs running during the measurement window.
- Deployments, autoscaling, or maintenance activity.
- Unisolatable load sources and how they affect conclusion confidence.

If the goal is probing standalone SUT limits, use an isolated environment or control background load. If the goal is simulating real operations, preserve representative background load and document how it is measured. Do not discard a background load spike from the report solely because the generator did not create it; it still shaped actual test conditions.

## 10. Recording Workload in the Test Manifest

Each run should have a manifest storing workload setup, environment, and measurement milestones. The example below illustrates required fields; replace values with actual configurations.

~~~yaml
run_id: reliability-load-2026-12-10-001
scenario: single-node-failover
environment: staging
sut:
  version: build-reference
  nodes: 3
  topology: one-region-three-replicas
workload:
  model: open-loop
  target_rate_rps: 600
  achieved_rate_rps:
    average: 594
    min: 588
    max: 601
  mix:
    read: 70
    create: 20
    update: 10
  payload_bytes:
    median: 2048
    p99: 51200
  duration:
    warmup_seconds: 600
    baseline_seconds: 1200
    fault_window_seconds: 600
    recovery_seconds: 900
  data:
    records: 10000000
    hot_key_share_percent: 5
load_generators:
  count: 2
  locations:
    - load-zone-a
    - load-zone-b
observations:
  gateway_ingress_rps: 590
  completed_throughput_rps: 575
  background_load_recorded: true
fault:
  type: node-loss
  target: replica-2
  requested_at_utc: "2026-12-10T02:30:00Z"
  confirmed_at_utc: "2026-12-10T02:30:03Z"
result:
  workload_valid: true
  notes: "Illustrative values only"
~~~

Manifests should retain both intended configuration and observed measurements. Do not store achieved rate as a single scalar if it fluctuates heavily; retain time series or histograms to reveal whether load dipped during the fault phase. Also save generator version, distribution parameters, data seeds, and configuration checksums for reproducibility.

Fields can be extended per tool: latency histograms, in-flight counts, retry counts, queue depth, generator CPU/memory, gateway status codes, background traffic, and autoscaling timestamps. Avoid putting secrets or personal data in manifests.

## 11. Example Analysis of a Failover Result

Suppose a service has three replicas and an open-loop workload targeting 600 RPS. Post warm-up, the generator achieves an average of 594 RPS; the gateway records 590 RPS; completed throughput is 575 RPS. Read/write transaction mix is 70/30. During baseline, p95 and p99 latencies sit within SLOs, queue depth is steady, and replicas show comparable resource usage.

When one replica stops:

- The generator maintains near 600 RPS.
- The gateway continues receiving near baseline load.
- The two remaining replicas absorb the shifted traffic.
- CPU and connection usage rise yet stay within defined limits.
- Queue depth spikes briefly and then stabilizes.
- Availability dips during the switchover window without breaching the scenario's error budget.
- Acknowledged transactions are reconciled with zero duplicates or losses exceeding RPO.

If this evidence is verified and acceptance criteria pass, you can conclude the cluster tolerates single-replica loss under the described workload. If the generator only emitted 350 RPS during the fault, even with zero gateway or SUT errors, the result does not prove failover capability at 600 RPS. If the gateway received full load yet completed throughput dropped below thresholds and queues grew continuously, that is evidence the SUT failed criteria under these load conditions.

This example shows conclusions must rest on achieved load and load actually traversing the system, not merely configured target rates.

## 12. Workload Validity Criteria and Stop Conditions

Before starting, define criteria for a workload to be considered valid. For example:

- Generators are calibrated and retain sufficient resources.
- Achieved rate falls within the defined tolerance of target across measurement windows.
- Transaction mix and data distribution match configuration.
- Gateway ingress reconciles against generator-sent requests.
- No unexpected tasks substantially alter background load.
- Warm-up and baseline durations suffice to confirm steady state.
- Telemetry has adequate resolution and zero gaps affecting criteria.
- Faults are confirmed active and cleanly removed per procedure.

Stop conditions may include lost generator heartbeats, achieved rate falling below threshold, queues or resources breaching safety limits, error rates exceeding thresholds, lost observability, or detected data corruption. Thresholds must be set upfront to avoid arbitrary decisions mid-incident.

If the workload becomes invalid during part of a measurement window, mark the exact affected interval. Certain criteria might still be evaluated using independent sources, yet never use under-loaded intervals to claim resilience at target load. If initial conditions or environment states go unverified, classify the run as INCONCLUSIVE/INVALID rather than PASS.

## 13. Reporting and Scoping Conclusions

A workload report should allow others to reproduce the run and understand its boundaries. A minimal report needs:

1. Objectives, hypothesis, and acceptance criteria.
2. Load model, target rate, achieved rate, completed throughput, and measurement windows.
3. Transaction mix, payloads, data, key distribution, and concurrent session counts.
4. Environment, topology, versions, configurations, and dependency states.
5. Pre-fault baseline, in-fault progression, and recovery phase.
6. Background load and environmental changes during the test window.
7. Metrics from generator, gateway, SUT, and dependencies.
8. Timestamps when fault was requested, confirmed, removed, and recovered.
9. Deviations from planned workload, telemetry gaps, and measurement limitations.
10. PASS/FAIL/INCONCLUSIVE verdicts for each criterion.

Write conclusions conditionally: in which environment the system was tested, what workload was achieved, which fault was confirmed, which criteria passed, and what data supports the finding. Avoid generalizing a single scenario into claims like "the system survives all failures" or "the system handles maximum load" without testing those cases.

## 14. Pre-Publication Checklist

- [ ] Workload documents load model, transaction mix, data, and duration.
- [ ] Target rate, achieved rate, accepted rate, and completed throughput are separated.
- [ ] Load generators are calibrated and health-monitored.
- [ ] Gateway and SUT confirm load actually received and processed.
- [ ] Baseline reached steady state prior to fault injection.
- [ ] Load was sustained or varied strictly per design during the fault window.
- [ ] Load redistribution per node, partition, and dependency is recorded during failover.
- [ ] Background load and environmental changes are documented.
- [ ] Latency is measured properly with coordinated omission noted.
- [ ] Data, queues, retries, and indeterminate transactions are reconciled.
- [ ] Invalid load intervals and telemetry gaps are flagged.
- [ ] Conclusions apply strictly to verified load and fault conditions.

Load conditions are part of reliability evidence. When a workload is described in sufficient detail, verified from generator through gateway to SUT, and tracked across baseline, fault, and recovery, teams can explain precisely what the system withstood. A clearly scoped and reproducible conclusion is far more trustworthy than a standalone RPS figure or failover announcement.
