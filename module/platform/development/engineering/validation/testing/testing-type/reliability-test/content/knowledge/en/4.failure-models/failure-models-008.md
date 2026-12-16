# Defining Failure Points, Duration, Intensity, and Trigger Conditions

## Lesson Objectives

A fault injection scenario is repeatable and evaluable only when the team specifies where the fault is injected, how long it lasts, how strong it is, and under what conditions it starts. The same network or dependency fault type can produce vastly different outcomes depending on injection point, intensity, timing, and background load.

In reliability testing, these parameters turn generic questions like "can the system tolerate dependency failures?" into verifiable experiments. This lesson focuses on defining and recording the four dimensions of a scenario:

- **Failure point:** which component, boundary, or flow will receive the impact.
- **Duration:** when the fault starts and ends, how long it lasts, and whether it repeats.
- **Intensity:** the degree of applied degradation, such as error percentage, added latency, or stopped replica count.
- **Trigger condition:** which event or threshold causes the fault to begin.

After this lesson, you can design fault injection matrices, ramp impact controllably, define stop criteria, and gather evidence tied to SLIs/SLOs, failover, RTO/RPO, and data consistency.

## 1. Why document all four dimensions?

If you write only "simulate network loss," another executor will not know whether to block connectivity between two services, two regions, or client and API; block for 2 seconds or 20 minutes; drop 1% or 100% of packets; or start immediately at test launch versus under high load.

Missing any of these dimensions causes problems:

- **Not reproducible:** two test runs effectively simulate two different incidents.
- **Not comparable:** results across builds or environments do not share conditions.
- **Cannot find fault tolerance thresholds:** knowing only pass/fail without knowing at what level the system degrades.
- **Cannot pinpoint root causes:** multiple components or fault dimensions change simultaneously.
- **Cannot prove recovery:** observing only during fault injection without measuring recovery time and post-removal state.

A good scenario links fault parameters to hypotheses, observed metrics, and pass criteria. Example: "When Inventory Service adds 800 ms latency for 5 minutes at 70% expected load, Order API must keep p95 within SLO or reject controllably, create no duplicate orders, and drain backlogs within defined limits."

## 2. Defining the failure point

The failure point is the location where the team introduces an abnormal condition. This point must be concrete enough to tell which components impact will propagate through.

### 2.1. Injectable layers

| Layer | Failure point examples | Impact to observe |
|---|---|---|
| Client or caller | Short timeouts, dropped connections, request retries | Caller-visible results, retries, late-completing operations |
| API/gateway | Rejecting a percentage of requests, adding latency, limiting connections | Request availability, 429/5xx, latency, and routing |
| Service instance | Stopping a replica, throttling CPU/memory, halting worker intake | Failover, load shifting to other instances, pools, and backlogs |
| Dependency | Making database, auth service, or inventory service respond slowly/fail | Timeouts, circuit breakers, fallbacks, and cascading errors |
| Network | Adding latency, jitter, packet loss, or isolating a connection path | Partial failures, timeouts, partitions, and resynchronization |
| Message broker/consumer | Pausing consumers, slowing ACKs, or disrupting broker connections | Unprocessed message counts, backlog age, duplicate or missing messages |
| Storage/data path | Slowing I/O or stopping a replica from receiving updates | Commits, replication lag, consistency, and recovery capability |
| Scheduler/background worker | Pausing periodic jobs or reducing worker counts | Delayed jobs, backlogs, overlapping runs, and convergence time |

### 2.2. Choosing failure points by hypothesis

Do not choose failure points just because a tool supports them out of the box. Start from a risk in the business flow:

1. Identify the function and its dependent steps.
2. Select a component capable of causing failure or degrading functional quality.
3. Define the boundary where the fault is injected and where outcomes will be observed.
4. List downstream components that may suffer impact.
5. Choose telemetry to distinguish errors at the injection point from downstream propagation consequences.

For example, when testing the ordering flow, the failure point may be the connection between Order API and Inventory Service. Observed outcomes include not only Inventory Service responses, but also Order API processing time, failed request rate, waiting workers, created orders, and inventory synchronization state.

### 2.3. Blast radius

Failure point and blast radius are distinct concepts. Failure point tells where we intervene; blast radius tells how many components, users, or data records can be affected.

Before running, specify:

- One instance, one replica, one zone, or the entire service.
- One endpoint, one tenant, one request type, or all flows.
- One isolated dependency or an entire network path.
- Which test data may be modified.
- Which components must continue operating during the test.

Start with the smallest scope sufficient to test the hypothesis. If the goal is proving bulkheads isolate the inventory dependency, target only that dependency's pool or connections and observe an unrelated flow continuing to work. Taking down the entire network will not distinguish bulkhead effectiveness.

## 3. Defining duration

Duration describes how long a fault is maintained. Distinguish configured fault duration, actual effective impact duration, and post-removal recovery duration.

### 3.1. Timestamps to record

| Milestone | Meaning |
|---|---|
| `t_prepare` | System reached baseline state and is ready for testing |
| `t_trigger` | Trigger condition satisfied and fault injection command begins |
| `t_effective` | Telemetry confirms the fault actually impacted the target |
| `t_release` | Fault is removed or abnormal condition ends |
| `t_recovered` | End-to-end functionality returns to defined stability criteria |

Configured fault duration can differ from effective impact duration. For instance, a tool blocks connections for 60 seconds, yet the service begins failing only after the connection pool exhausts at second 20. Recording both applied and effective timestamps explains results far more accurately.

### 3.2. Duration patterns

- **Pulse:** inject fault briefly to test timeouts, retries, reconnects, or disruption detection.
- **Sustained:** hold fault long enough to test isolation, backlog accumulation, resource exhaustion, or failover.
- **Intermittent:** toggle fault on/off periodically to test flapping tolerance, connection stability, and retry behavior.
- **Stepped progression:** increase duration across runs to find the threshold where the system starts degrading.
- **Event-bound:** maintain fault until an observable condition occurs, such as circuit breaker opening or failover completing; still enforce a maximum duration to prevent infinite runs.

### 3.3. Choosing appropriate duration

Duration must match the mechanism under test:

- Testing timeouts may require only several consecutive timeouts.
- Testing circuit breakers needs enough time to cross opening thresholds and observe half-open states.
- Testing failover must cover fault detection, traffic switchover, and end-to-end transaction verification.
- Testing backlogs needs enough time for queues to accumulate and then tracking drain speed.
- Soak tests must run long enough to observe resource trends, scheduled tasks, and cumulative errors.

No default duration fits every fault type. Document the rationale for choosing duration and end criteria. When measuring RTO, measure until functionality operates stably, rather than stopping the clock when a process finishes restarting.

## 4. Defining intensity

Intensity describes the strength/severity of the abnormal condition. Express it in measurable or configurable units instead of vague terms like "a few errors" or "high load."

### 4.1. Intensity by fault type

| Fault type | Usable intensity parameters | Illustrative examples |
|---|---|---|
| Request failure | Percentage of rejected or failed requests | 1%, 5%, 20% of dependency requests fail |
| Latency injection | Added delay, distribution, and jitter | Fixed +200 ms or random 100–800 ms |
| Network loss | Packet loss rate, jitter, bandwidth cap | 0.5% packet loss or bandwidth cap on test link |
| Instance failure | Number of stopped replicas/workers | Stop 1 of 4 replicas |
| Resource pressure | CPU quota, memory limit, I/O throughput | Reduce CPU quota of test worker |
| Queue/consumer | Worker count, ACK rate, pause duration | Reduce consumers from 8 to 2 workers |
| Data fault | Percentage of test records malformed or missing fields | Small batch of invalid test payloads |

Values in the table only illustrate how to express parameters. Select thresholds based on architecture, background load, environment limits, and business requirements.

### 4.2. Stepping intensity incrementally

A useful approach is starting low, observing reactions, and ramping up gradually. Example for a slow dependency:

1. Baseline: normal latency, no fault injected.
2. Mild: add +100 ms.
3. Moderate: add +500 ms.
4. High: add +1,500 ms or close to caller timeout.
5. Limit level: execute only if environment and safety criteria permit.

At each step, record p95/p99, timeout rate, throughput, queue depth, retry count, and circuit breaker state. Do not advance to the next level if the current level already crossed stop thresholds or data has not been reconciled.

### 4.3. Intensity is more than error percentage

For network latency, identical average delays create different impacts if one case is steady while the other has high jitter. For replica failures, stopping one replica in a 3-replica cluster differs from stopping one in a 20-replica cluster. Therefore, also record denominators and distributions:

- "Stop 1 replica" must state total replica count and that replica's role.
- "Fail 5% of requests" must state whether 5% is random, per tenant, per zone, or per request type.
- "Add 500 ms" must state fixed delay or random distribution, and whether a maximum cap exists.
- "Reduce CPU" must state initial quota, updated quota, and effective timestamp.

### 4.4. Avoid changing multiple variables at once

If you simultaneously add latency, drop packets, and stop a replica, results cannot tell which factor caused failures. During root-cause isolation, change one primary variable at a time while keeping other conditions stable. Once individual impacts are understood, design combined tests to check fault interactions.

## 5. Defining trigger conditions

Trigger conditions govern when a fault starts. Triggers must be determinable via clear events or measurements, reproducible, and backed by fallback timeouts.

### 5.1. Time-based triggers

Fault starts after a fixed wait from test start or after baseline stabilizes for a defined window.

Example: after load holds steady for 5 minutes, stop one worker for 60 seconds. This is simple and reproducible, yet if load fails to reach expected conditions, the fault may start in an unintended state.

### 5.2. Metric-threshold triggers

Fault starts only when a metric hits a threshold:

- CPU utilization exceeds 70% for 2 minutes.
- Queue depth exceeds 1,000 messages.
- Request rate stays steady above 500 requests/second.
- Baseline p95 latency stays within a predefined range.

Use observation windows and sustained duration conditions (*for duration*) to avoid firing on brief spikes. Specify metric sources, scrape intervals, and behavior when metrics drop out.

### 5.3. Business-event triggers

Faults can start after an event in the test flow, such as:

- When the first test transaction commits.
- When a consumer receives a message with a specific operation ID.
- When failover begins or a replica is marked unhealthy.
- When a test data batch passes through a specific processing step.

This places the fault right at the business phase under test. Use correlation IDs or event markers to identify the trigger event precisely.

### 5.4. Manual or test-orchestrator triggers

Operators or test harnesses can initiate faults after confirming readiness conditions. This suits multi-step tests, provided operators/processes, timestamps, and confirmation results are logged. Avoid unlogged manual actions that hamper repeatability.

### 5.5. Triggers must have timeouts and abort conditions

If a trigger condition never happens, the test must not wait forever. Define:

- Maximum wait time for the trigger.
- Action on trigger timeout: mark test invalid, abort, or rerun.
- Abort conditions if baseline is unstable or telemetry is insufficient.
- How to confirm the fault actually took effect.

Do not treat "sent fault command" as proof the fault took effect. Check metrics, logs, or state right at the failure point.

## 6. Combining the four dimensions into a repeatable scenario

A complete description should include at least these fields:

| Field | Content to record |
|---|---|
| Objective | Risk or hypothesis to verify |
| Failure point | Impacted component, connection, zone, or flow |
| Scope | Replicas, endpoints, tenants, requests, or test data |
| Intensity | Value, units, distribution, and denominator |
| Duration | Start time, hold duration, repetition pattern, and observed recovery time |
| Trigger | Event/threshold, evaluation window, trigger wait timeout |
| Background load | Request rate, concurrency, transaction mix, and system state |
| Metrics | Availability, latency, throughput, queue, correctness/consistency SLIs |
| Pass criteria | Acceptable thresholds and expected behavior |
| Stop conditions | Safety thresholds, data errors, scope spillover, or lost telemetry |
| Recovery | Fault removal, functional verification, and data reconciliation |

An example configuration can be expressed in YAML:

```yaml
scenario: inventory_dependency_slowdown
objective: verify_order_service_isolation
target:
  component: inventory-service
  boundary: order-api-to-inventory
  scope: test-tenant-only
fault:
  type: added_latency
  intensity:
    distribution: fixed
    value: 800ms
  duration: 5m
trigger:
  type: metric_threshold
  metric: test_request_rate
  condition: above
  threshold: 200rps
  for: 2m
  timeout: 10m
load:
  concurrency: 100
  request_mix: representative
observe:
  - availability
  - latency_p95
  - latency_p99
  - timeout_rate
  - retry_rate
  - queue_depth
  - duplicate_operations
recovery:
  verify_end_to_end: true
  reconcile_operations: true
  max_recovery_time: 10m
```

This is an illustrative configuration showing how to record dimensions. Metric names, units, duration formats, and condition syntax must adapt to the real test harness. Do not use example thresholds directly without determining SLOs, representative load, and environment limits.

## 7. Practical example: testing a slow dependent service

Suppose Order API calls Inventory Service before confirming orders. The team wants to test whether Order API isolates faults when Inventory Service slows down.

**Hypothesis:** When Inventory Service adds 800 ms latency for 5 minutes under 200 requests/second background load, Order API must not exhaust the entire worker pool; flows not depending on inventory must continue working; no duplicate orders or wrong inventory confirmations occur.

**Design:**

1. Select the exact Order API → Inventory Service boundary as the failure point.
2. Apply the fault only to test tenants and test data.
3. Wait until request rate stays above 200 requests/second for 2 minutes before triggering.
4. Add fixed 800 ms latency for 5 minutes.
5. Maintain representative load and record baseline before the fault begins.
6. Monitor p95/p99, timeouts, retries, circuit breakers, pool utilization, queue depth, and request success rate.
7. Remove the fault, monitor backlogs, and wait for end-to-end transactions to stabilize.
8. Reconcile operation IDs to identify committed, uncommitted, or duplicated operations.

**Illustrative pass criteria:** circuit breaker opens per configured threshold; worker pool does not exhaust; independent flows still meet SLO; affected requests stay within the test's error budget; after fault removal, functionality returns to steady state within 10 minutes; no lost or duplicate transactions occur.

If the system fails, analyze whether the cause stemmed from timeouts not propagating to the dependency, unbounded retries, bulkheads failing to separate pools, or triggers firing before baseline stabilized. Evidence must share timestamps and operation IDs to connect cause with outcome.

## 8. Designing an experimental matrix

A matrix helps explore impact across dimensions while keeping results explainable. You do not need to run every combination from the start. Begin with a baseline, vary one key parameter, then expand to interactions once individual effects are understood.

### 8.1. Intensity and duration matrix

Example for latency injection faults:

| Intensity | 30 seconds | 2 minutes | 10 minutes |
|---|---|---|---|
| +100 ms | Measure short reaction | Check retries/reconnects | Observe resource accumulation |
| +500 ms | Measure tail latency | Check timeouts and circuit breaker | Check backlog and recovery capability |
| +1,500 ms | Near caller timeout | Check fault isolation | Run only if safety conditions permit |

In each cell, record the same metric set and load conditions. If one level already crossed stop thresholds, do not run stronger cells merely to finish the matrix.

### 8.2. Trigger matrix

| Trigger | Test question | Risk to control |
|---|---|---|
| After 5m baseline | How does the system react at steady load? | Baseline may not be steady if load fluctuates |
| When request rate crosses threshold | Can it tolerate faults under high load? | Short spikes can trigger falsely |
| When queue depth crosses threshold | Does the fault grow backlog faster than processing capacity? | Delayed metric updates or data loss |
| After a specific operation ID | Does the fault hit the exact transaction under test? | Event marker not recorded |
| When failover begins | How does the system handle faults during zone switchover? | Repeated triggers or firing in wrong phase |

### 8.3. Combined experiments

After understanding individual faults, test interactions such as a slow dependency during high load, or stopping one replica while a zone experiences network jitter. When doing so:

- Clearly record activation order and overlap windows between faults.
- Ensure each fault can be identified and removed independently.
- Measure cumulative impact on availability, latency, resources, and data.
- Compare against single-fault results to identify interactions.
- Bound blast radius and enforce overall stop conditions.

## 9. Stop conditions and safe recovery

Fault injection must have clear stop points. A test must auto-stop or be stopped when:

- Error rate, latency, or queue depth crosses approved safety thresholds.
- Signs of data loss, unreconcilable duplicate writes, or split-brain appear.
- Fault spills outside selected tenants, instances, zones, or dependencies.
- Critical telemetry drops out, making impact impossible to determine.
- The system fails to recover within maximum duration.
- Test environment affects out-of-scope users or workloads.

Recovery procedures should include:

1. Remove the fault and verify original configuration is restored.
2. Check processes, connections, replicas, and workers returned to expected states.
3. Monitor queue drain, replication lag, and in-flight tasks.
4. Reconcile data by operation IDs, sequences, record counts, and unique keys.
5. Run end-to-end transactions to confirm functionality truly works.
6. Measure time from incident start to steady-state recovery; compare against RTO/RPO.
7. Archive fault configs, logs, metrics, traces, and test results for repeatability.

Do not mark recovery successful merely because the fault-removal command succeeded or health checks turned green. Evidence at functional and data levels is required.

## 10. Relationship to SLIs/SLOs, RTO, and RPO

Fault parameters carry meaning only when results are compared against service objectives:

- **Availability SLI:** ratio of successful probes or valid requests during the fault and post-removal.
- **Latency SLI:** p95/p99 and end-to-end completion time when dependencies slow down or load spikes.
- **Throughput:** work completion capacity and backlog drain speed.
- **Correctness/consistency:** counts of missing, duplicate, out-of-order, or unconverged operations.
- **RTO:** time until end-to-end functionality recovers stably.
- **RPO:** rollback distance of the recovered data point relative to a reference milestone.

For instance, a 5-minute fault does not mean RTO is 5 minutes. If the fault is removed at minute 5 yet the backlog needs another 4 minutes to clear and end-to-end transactions stabilize, recovery time must count until the agreed steady-state milestone. Likewise, RPO cannot be deduced from fault duration; verify timestamps/sequences of actually recovered data.

## 11. Result recording template

```text
Scenario name:
Hypothesis:
Environment and version:
Background load and baseline:
Failure point:
Blast radius:
Intensity and units:
Configured duration:
Trigger timestamp:
Trigger type and timeout condition:
Fault effective timestamp:
Fault removal timestamp:
Availability SLI:
Latency/throughput/queue:
Data impact:
Did stop condition occur:
Steady-state recovery timestamp:
Measured RTO/RPO:
Pass/fail result:
Logs, metrics, traces, and operation IDs:
Deviations from hypothesis:
Next actions:
```

## 12. Common mistakes

- **Recording only the fault name:** omitting injection point, intensity, and scope makes it irreproducible.
- **Omitting denominators:** "stop one replica" without stating how many replicas the cluster has.
- **Using configured duration as outage duration:** ignoring detection latency and recovery time.
- **Triggering immediately at test start:** baseline is not yet steady, making fault impact inseparable.
- **Using triggers without timeouts:** tests can hang infinitely if the condition never occurs.
- **Changing multiple variables simultaneously:** prevents identifying which factor caused the outcome.
- **Continuing to ramp intensity after hitting stop thresholds:** creates risk outside test scope.
- **Observing only during the fault window:** missing backlogs, divergent data, and slow recovery.
- **Treating a successful fault-removal command as recovery:** does not prove end-to-end transactions and data accuracy.

## 13. Completion checklist

- [ ] Failure point is identified down to a specific component/boundary.
- [ ] Blast radius and test data are bounded.
- [ ] Intensity has clear units, denominators, distributions, and values.
- [ ] Duration includes start, end, and recovery observation windows.
- [ ] Trigger has conditions, evaluation windows, and wait timeouts.
- [ ] Baseline stabilizes before the fault is triggered.
- [ ] Each run has verifiable hypotheses, metrics, and pass criteria.
- [ ] Stop thresholds, fault removal methods, and recovery procedures exist.
- [ ] Data, backlogs, and transactions are reconciled post-recovery.
- [ ] Configs, timestamps, logs, metrics, traces, and RTO/RPO results are saved.

A fault injection scenario is reproducible when others know exactly where impact hits, how long it lasts, how strong it is, and under what conditions it starts. Tying these four dimensions to background load, SLIs/SLOs, stop conditions, and recovery evidence makes reliability test results comparable, explainable, and actionable for system improvement.
