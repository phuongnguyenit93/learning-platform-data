# Keeping the Workload Running During Fault Injection and Recovery

A reliability test typically has three phases: measuring a baseline, actively injecting a fault, and observing recovery. If the test runner stops or reduces load the moment a fault appears, and only resumes sending requests after the system is healthy again, the team misses a critical part of real-world behavior. Users keep sending requests while dependencies are slow, nodes fail over, or queues are reprocessed. The system must recover while continuing to serve incoming work.

Therefore, for scenarios testing fault tolerance under load, **the workload must continue uninterrupted across baseline, fault, and recovery phases under the same defined model**. The primary changing variable is the fault itself: enabled during the fault phase and removed during the recovery phase. Keeping the workload steady enables fair comparison of SLIs/SLOs, resources, queues, and data accuracy across phases.

Within the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, this structure supports measuring dependency faults, overload, fault injection, failover, long-running tests, and recovery evidence against RTO/RPO. This lesson focuses on sustaining representative load, controlling the load generator, and verifying the system returns to stability while new requests continue arriving.

## 1. Why the Workload Must Continue When a Fault Occurs

In production, traffic rarely stops automatically when a dependency slows down or a node drops. Gateways still receive requests; clients still submit operations; message brokers still ingest events; users may retry. If a test halts the workload the instant a fault starts, the system may appear to recover quickly simply because no new work is competing for resources.

Keeping the workload running helps answer crucial questions:

- How many valid requests can the system still handle while a dependency is failing?
- Do timeouts, retries, circuit breakers, and load shedding contain blast radius while continuing to serve priority journeys?
- Once the fault is removed, does the service recover while new requests continue arriving?
- Does queue backlog shrink or continue growing under sustained load?
- Do replicas catch up with new data while still serving reads and writes?
- Do SLIs/SLOs return to and hold within thresholds, or did they only look better because the test runner lowered load?
- Are duplicate transactions, dropped events, or lost acknowledged writes introduced during state transitions?

If the workload stops during the fault phase, measurements only reflect recovery while the system is nearly idle. If the workload is reduced during recovery, the team may miss that the backlog cannot drain or that post-failover capacity is insufficient to process queued work alongside new requests.

## 2. Three Phases Under One Load Model

A basic scenario comprises baseline, fault, and recovery. Define the workload before running and preserve the same arrival rate, concurrency, operation mix, data, and think time across phases, unless changing one of those is an intentional experimental variable.

```mermaid
flowchart LR
    A[Baseline\nWorkload runs steadily] --> B[Fault\nWorkload unchanged\nFault injected]
    B --> C[Recovery\nWorkload unchanged\nFault removed]
    C --> D[Verify\nSLI/SLO stable\nQueue drained and data reconciled]
```

| Phase | Workload | System Condition | What to Record |
|---|---|---|---|
| Baseline | Start and sustain at representative level | No active fault; stable system | Error rate, p95/p99, throughput, resources, queues, data state |
| Fault | Continue with the same load model | Inject latency, packet loss, node failure, dependency outage, or chosen fault | Degradation extent, blast radius, retries, failover, queue growth, invariants |
| Recovery | Continue with the same load model | Remove fault; system must recover and process backlog | Time for SLIs to return, queue drain, resource headroom, replica catch-up, RTO/RPO |
| Verify | Hold load long enough per confirmation window | No remaining fault; state must stabilize | SLIs/SLOs sustained, no recurrence, consistent data, and backlog processed |

The Verify phase is the observation period after metrics first return inside thresholds. Do not declare recovery at the very first healthy-looking sample; require a pre-defined stability window.

## 3. Defining the Workload Before Starting

The workload must represent the user behavior or background system that the test intends to simulate. A single requests/second figure is usually insufficient to describe load.

Elements to specify:

- **Arrival rate:** number of requests or events submitted per second/minute.
- **Concurrency:** number of simultaneous operations being processed or waiting.
- **Workload mix:** read/write ratio, endpoints, tenants, transaction types, and payload sizes.
- **Think time:** pause interval between actions of a virtual user if simulating user behavior.
- **Data profile:** size, distribution, hot keys, tenant skew, and data state.
- **Client behavior:** deadlines, timeouts, retries, backoff, and idempotency matching real behavior.
- **Duration:** lengths of baseline, fault, recovery, and verify phases.
- **Offered load and achieved throughput:** work emitted versus work completed by the system.

For example, a checkout flow might comprise 60% inventory reads, 25% order creation, and 15% status queries. If the test only sends read requests, it fails to test transactions, idempotency, or failover consistency. The workload mix must reflect the operations generating load and risks tied to the hypothesis.

Keep seeds or input data reproducible so runs are comparable. If each phase uses a completely different dataset, differences in outcomes may stem from the data rather than the fault.

## 4. Choosing the Appropriate Load Generation Model

The two common load generation models have distinct properties:

**Open-loop (arrival-rate driven):** the test runner schedules requests at a configured arrival rate, without waiting for the previous request to finish before sending the next. This model fits when keeping offered load independent of system response times, such as continuous user traffic or event streams. Monitor requests delayed right at the load generator, requests failing to send on time, and cap outstanding work to avoid unbounded local backlogs on the generator.

**Closed-loop (concurrency/user driven):** a virtual user sends the next operation only after the prior one completes, optionally adding think time. When the system slows down, request generation drops automatically. This fits if real users genuinely wait for responses before continuing, though it can reduce offered load during faults and obscure the actual pressure the system must withstand.

| Attribute | Open-Loop | Closed-Loop |
|---|---|---|
| Primary control | Request arrival rate | User count/concurrency |
| When system slows down | Offered load follows schedule if generator has capacity | Throughput typically drops as users wait for responses |
| Measurement risk | Generator falls behind or builds local backlog | Coordinated omission and load throttling with responses |
| Best suited when | Arrival rate must stay independent of response time | Simulating sequential users with think time |

Neither model is universally right. Choose according to the real load source and document interpretation rules. If using closed-loop, do not claim the system handles a fixed arrival rate based solely on a fixed user count. If using open-loop, prove the load generator has enough CPU, network, and connections to keep pace with the schedule.

With open-loop, log both the scheduled send time and actual send time. If the generator bottlenecks, latency calculated from actual send time understates user experience; measure scheduled-to-completion latency or explicitly report requests delayed before leaving the generator.

## 5. Keeping Workload Consistent Across Baseline, Fault, and Recovery

For a fair comparison, keep the following steady:

1. Same target arrival rate or concurrency.
2. Same endpoint and operation type ratios.
3. Same payload sizes, tenant distributions, and data characteristics.
4. Same client timeout/retry behavior, unless that is a tested variable.
5. Same generator count, network placement, and generator configuration.
6. Same measurement windows and SLI/SLO calculation rules.

Explicitly record phase transitions. The test runner should emit `baseline_started`, `fault_started`, `fault_ended`, and `recovery_verified` events tagged with `test_run_id` and `scenario_id`. The fault injector and workload generator must share synchronized clocks or reconcilable timestamps.

To test multiple load levels, design separate runs with different arrival rates. Within each run, maintain the target load level across all phases. Never alter the workload between fault and recovery and then attribute the difference to the recovery mechanism.

Some real workloads have cycles such as peak hours or batches. You can replay the same time-varying profile per run or hold one constant profile across all three phases. What matters is knowing which changes come from the workload and which come from the fault.

## 6. Measuring Offered Load, Achieved Throughput, and Backlog

During a fault, completed throughput may drop below arrival rate. The difference accumulates as backlog if the system or broker buffers pending work.

An approximate relationship is:

\[
\Delta Q \approx (\lambda - \mu) \times \Delta t
\]

Where:

- (Q) is the number of pending tasks.
- (lambda) is the incoming work rate (arrival rate).
- (mu) is the completed work rate (service/completion rate).
- (Delta t) is the observation interval.

If (lambda > \mu), queues tend to grow. Once the fault is removed, queues only shrink if completion capacity exceeds the rate of new incoming work—that is, (mu > \lambda). If recovered throughput merely equals arrival rate, old backlog may never drain.

A simple estimate for backlog drain time is:

\[
T_{drain} \approx \frac{Q_{backlog}}{\mu - \lambda}
\]

This formula is only an approximation assuming relatively steady arrival and completion rates, uniform task costs, and no other bottlenecks. In real systems, measure task size distributions, queue priorities, retries, and load fluctuations.

Track both offered load and achieved throughput. Looking only at throughput can make a system appear stable when it is only processing a fraction of incoming requests. Looking only at arrival rate does not prove the generator actually emitted everything. Cross-checking both sides exposes backlogs forming at the generator, gateway, broker, or service.

## 7. What Must Keep Running During Each Fault Type

The workload should continue under the defined model, while observations focus on each specific failure mode:

| Fault | Behavior to Keep in Workload | Metrics to Observe |
|---|---|---|
| Dependency latency | Keep sending journeys calling the dependency and independent journeys | Timeouts, retries, p99, pool utilization, blast radius |
| Dependency unavailable | Keep sending dependency-dependent operations and independent operations | Fallbacks, circuit breakers, success rates per journey |
| Node/zone failure | Maintain request mix across rerouting | Error bursts, failover time, spare capacity, SLIs |
| Overload | Maintain selected target arrival rate or concurrency | Offered/achieved throughput, queues, saturation, load shedding |
| Replica lag | Continue reads/writes following read-after-write or eventual consistency patterns | Data age, replication lag, versions, and invariants |
| Consumer restart | Continue publishing events while consumer stops/restarts on another node | Consumer lag, redeliveries, duplicates, dead-letter, commits |
| Disk/IO degradation | Maintain representative read/write operations | I/O latency, queue depth, write durability, and p99 |

Not every request must succeed during the fault phase. A scenario may permit bounded degradation per SLO or graceful degradation. What is mandatory is defining those bounds in advance and ensuring operations are never falsely acknowledged, duplicated, or allowed to exceed blast radius.

## 8. The Recovery Phase Still Requires Incoming Load

Recovery is not merely the instant the fault injector turns off. The system may still hold backlogs, pending retries, lagging replicas, or cold caches. Therefore, continuing the workload tests recovery under realistic resource contention.

During the recovery phase, observe:

- **Service restoration:** do valid completion rates, p95/p99, and error rates return to SLO?
- **Queue drain:** does backlog shrink while new work keeps arriving? Does drain time meet targets?
- **Capacity headroom:** does the service have enough capacity to process both the new arrival rate and the remaining backlog?
- **Retry recovery:** are retry queues processed in a controlled way without triggering retry storms once the dependency recovers?
- **Replica catch-up:** does replication lag drop below thresholds and do reads meet freshness requirements?
- **Data correctness:** do acknowledged writes persist, are indeterminate operations reconciled, and are duplicate records/transactions absent?
- **Stability:** do SLIs remain steady throughout the verify window rather than oscillating as backlog drains?

If load drops the moment the fault ends, queues might drain quickly even when production traffic would persist. That does not prove sufficient recovery capacity. If the workload stays active and queues continue growing, the system lacks adequate headroom or the fault has not actually been resolved.

## 9. Distinguishing Fault Ended from System Recovered

These two milestones are distinct:

- **Fault ended:** the injected fault condition has been removed, e.g., network latency returns to normal or the node restarts.
- **System recovered:** the service has returned to SLI/SLO criteria, backlog has cleared per targets, data is consistent, and operational state is stable.

A node may appear healthy while the load balancer has not routed traffic back properly; a database may accept connections while replica lag remains high; a consumer may restart while a dead-letter queue still holds unprocessed events. Thus, recovery time should not be measured only up to when the injector stops or processes report healthy.

Pre-define recovery criteria, such as: error rate and p99 below thresholds continuously over a stability window; queue depth within bounds; replication lag below threshold; reconciliation showing zero discrepancies. Only when all these conditions hold is `recovery_verified` reached.

## 10. Connecting Continuous Workload to RTO and RPO

**RTO (Recovery Time Objective)** is the target duration to restore a service to an acceptable operating level. Keeping the workload running makes it clear when failure starts and when user journeys truly return to SLO. State clearly whether RTO ends at service restoration or includes data recovery; if the two milestones differ, report them separately.

**RPO (Recovery Point Objective)** is the maximum acceptable data loss. While the workload runs, the test runner must record a list of acknowledged transactions/events with IDs and timestamps. After failover/recovery, reconcile those writes against recovered data sources to determine the final point of consistency.

Data checks should include:

- Every contractually acknowledged write survives recovery.
- Retries do not create duplicate transactions or reservations; reconcile using idempotency keys.
- At-least-once processed events do not cause unintended duplicate business side effects.
- Replica/cache data honors freshness limits.
- Queued backlogs drain, retry, or route to dead-letter per policy; no work is silently dropped.
- Final business state matches the authoritative source.

RPO cannot be inferred solely from queue counts or replication lag without reconciling actual data. Identify which operations were acknowledged and which data recovery point is consistent.

## 11. Designing Safe Stop Conditions

Keeping a workload running continuously does not mean running indefinitely when the system breaches safety bounds. Before execution, define stop conditions and who/what has authority to trigger them:

- Impact leaks outside authorized tenants, regions, or test environments.
- Data loss, duplicate transactions, split-brain, or tenant isolation breaches occur.
- Error rates, latency, CPU, memory, disk, or queues exceed approved abort thresholds.
- Load generator or telemetry pipeline loses capacity or trustworthiness.
- Fault injector targets the wrong component or exceeds duration.
- System fails to recover within test bounds and risks impacting shared systems.

When a stop condition hits, halt fault injection first or follow the defined procedure, then throttle/stop the workload safely if needed to return the environment to a safe state. Record the stop timestamp and reason; never interpret an aborted run as a completed recovery.

If the goal is measuring recovery under load, stop the workload only after verify conditions are met or a safety stop triggers. Do not manually lower load just to turn dashboards green.

## 12. Practical Example: Slow Inventory Then Recovery While Checkout Continues

Suppose checkout calls inventory to reserve stock, payment to charge funds, and order service to create an order. The team wants to verify whether slow inventory exhausts workers or causes duplicate orders/payments, and how long recovery takes once the dependency recovers.

**Workload setup:** run a representative arrival rate, keeping fixed ratios of new checkout creations, status queries, and independent reads. Use test data with unique IDs and stable idempotency keys. The load generator logs scheduled, sent, completed, and locally delayed requests.

**Baseline:** sustain the workload until p95/p99, error rates, throughput, pool utilization, and queues stabilize. Save order/reservation/payment counts as a reconciliation anchor.

**Fault:** inject latency into inventory for the planned window. Do not stop the workload. Monitor timeouts, retries, circuit breakers, worker pools, queues, accurate checkout rate, and impact on unrelated journeys.

**Recovery:** remove latency while keeping the same arrival rate and workload mix. Monitor whether queues shrink, whether inventory has capacity for both new requests and backlog, whether p99 returns to SLO, and whether pending requests finish in valid states.

**Verify:** hold the workload for an additional stability window. Reconcile orders, reservations, and payments via idempotency keys; confirm zero lost acknowledged writes, zero duplicate transactions, and all queued work handled per policy.

The test passes only when defined criteria hold across both fault and recovery phases. If p99 returns within thresholds only after load decreases, the test does not prove recovery under load. If queues keep growing after the fault ends, the system lacks sufficient capacity to recover under the sustained arrival rate.

## 13. Continuous Multi-Phase Workload Configuration Template

The template below illustrates how to describe a test run. Replace placeholders with load, windows, and thresholds approved by service owners.

```yaml
reliability_workload_run:
  run_id: checkout-recovery-001
  scenario: inventory-latency-and-recovery
  workload:
    model: open_loop
    arrival_rate: approved_requests_per_second
    mix:
      checkout: approved_share
      status_read: approved_share
      independent_read: approved_share
    data_profile: representative-test-data
    client_retry_policy: production-relevant-policy
  phases:
    baseline:
      duration: approved_baseline_window
      workload: continue
      fault: none
    fault:
      duration: approved_fault_window
      workload: continue_same_rate_and_mix
      injection:
        target: inventory-service
        type: controlled_latency
    recovery:
      duration: until_recovery_verified
      workload: continue_same_rate_and_mix
      injection: removed
    verify:
      duration: approved_stability_window
      workload: continue_same_rate_and_mix
      required:
        - sli_within_slo
        - backlog_within_limit
        - data_invariants_hold
  measurements:
    - offered_arrival_rate
    - achieved_throughput
    - generator_scheduled_to_send_delay
    - error_rate
    - p95_and_p99_latency
    - queue_depth_and_drain_rate
    - resource_headroom
    - replication_lag
    - transaction_reconciliation
  recovery_targets:
    rto: approved_target
    rpo: approved_target
  stop_conditions:
    - out_of_scope_impact
    - data_integrity_violation
    - generator_or_telemetry_invalid
    - safety_threshold_exceeded
```

In the report, explicitly note whether the workload was actually maintained across every phase. If the load generator bottlenecked or missed the arrival rate, evidence of load resilience may be insufficient. If the workload changed between fault and recovery, document that change and limit conclusions accordingly.

## 14. Common Mistakes

- **Stopping the workload when the fault begins.** Fails to observe impact under real load and underestimates degradation.
- **Reducing load when the fault ends.** Produces artificially fast queue draining, masking insufficient post-recovery capacity for new traffic.
- **Holding virtual users fixed without checking arrival rate.** When responses slow, closed-loop tests automatically reduce incoming requests.
- **Not monitoring the load generator.** A saturated generator delivers less load than planned, invalidating results.
- **Looking only at completed throughput.** Throughput may lag behind offered load while backlog builds.
- **Equating fault ended with system recovered.** Must verify SLIs/SLOs, queues, replicas, data, and a stability window.
- **Failing to keep workload mix and data consistent.** Differences across phases may stem from workload shifts rather than the fault.
- **Ignoring in-flight requests and retries.** Indeterminate transactions, duplicate events, or undrained queues may remain.
- **Omitting stop conditions.** Experiments can breach safety bounds when failures cascade.

Keeping the workload running through fault and recovery lets teams evaluate the system under conditions much closer to reality: new work keeps arriving while faulty components are isolated, replaced, or restored. When offered load is measured accurately, the workload mix stays consistent, backlogs are tracked, and data is reconciled, the team can prove not only that the system became healthy again, but that it recovered sufficient capacity to keep serving users within SLIs/SLOs and RTO/RPO targets.
