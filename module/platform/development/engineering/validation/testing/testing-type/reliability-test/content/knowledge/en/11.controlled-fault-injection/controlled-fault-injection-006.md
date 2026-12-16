# Bounding Duration, Intensity, and Target Count

## Learning Objectives

After this lesson, learners will be able to:

- Define the three primary bounds of a fault injection experiment: duration, fault intensity, and affected target count.
- Translate a reliability hypothesis into a test configuration with clear scope and stop conditions.
- Ramp fault levels in steps to observe degradation thresholds while keeping impact under control.
- Distinguish planned fault configuration from independently verified actual fault impact.
- Design automatic expiration, rollback, and post-test recovery verification mechanisms.
- Capture sufficient evidence to explain which components an experiment impacted, for how long, and at what intensity.

## 1. Why fault injection must be bounded

Fault injection introduces an intentional abnormal condition to test how a system responds. You might slow a dependency, increase network error rates, throttle CPU, stop an instance, or disrupt part of a processing flow. The goal is to observe fault tolerance, graceful degradation, and recovery against defined SLIs/SLOs and RTO/RPO.

An experiment has value only when impact scope is well understood. If a fault runs too long, hits too hard, or targets too many components, it can turn a controlled test into a widespread outage. Conversely, too mild or too brief an impact may fail to trigger the mechanism under test.

Three bounds must be defined before running:

1. **Duration:** when the fault starts, how long it is held, whether it ramps, and when it must be removed.
2. **Intensity:** how severely the fault impacts behavior—such as added latency, packet loss rate, error percentage, CPU cap, or percentage of stopped instances.
3. **Target count:** how many instances, nodes, zones, dependencies, requests, or user cohorts fall within experiment scope.

These three bounds interact. The same intensity may be safe when applied to one instance for tens of seconds, yet cause service unavailability when applied to most replicas for several minutes. Therefore, never describe a test merely by fault name like "network latency" or "kill pod"; specify duration, intensity, and targets.

## 2. Starting from hypothesis and acceptance limits

Before choosing parameters, write a verifiable hypothesis. Example:

> When the inventory API responds slowly, checkout must finish requests within its configured timeout, avoid holding threads indefinitely, create no duplicate orders, and drain backlogs once the dependency recovers.

The hypothesis must tie to:

- **Business flow:** checkout, payment, profile reads, message consumption, or another specific flow.
- **Invariants:** data rules that must always hold, such as one idempotency key creating at most one order.
- **SLIs/SLOs:** correct request success ratio, p95/p99, error rate, queue age, or other agreed metrics.
- **RTO/RPO if applicable:** recovery time and maximum permitted data loss.
- **Environment scope:** staging, pre-production, a test cell, or controlled production under an approved procedure.
- **Stop conditions:** thresholds requiring immediate fault termination and rollback.

Do not invent a universal threshold for every system. For instance, a 2% error rate may violate a payment service's SLO while being acceptable in an internal test on a non-critical endpoint. Use objectives and limits confirmed by the service owner.

## 3. Bounding duration

### 3.1 Choosing duration by mechanism under test

Duration must be long enough for the mechanism under test to manifest, but no longer than necessary. A brief network glitch can test retries and timeouts quickly. A circuit breaker test needs enough time for the breaker to open, hold open state, and probe recovery. A backlog test must sustain the fault long enough for queues to grow measurably, then monitor until drained.

| Phase | Purpose | What to record |
| --- | --- | --- |
| Baseline | Confirm the system is stable before fault injection. | SLIs/SLOs, load, queue depth, resources, and initial data state. |
| Apply/ramp | Initiate impact and ramp to chosen intensity. | Command time, time impact actually appeared, and activation delay. |
| Hold | Sustain the fault for the defined interval. | SLIs, errors, queues, fallback/retry behavior, and business invariants. |
| Remove | Clear the fault or let it auto-expire. | Removal start time and time impact was confirmed gone. |
| Recovery | Observe the system returning to steady state. | Backlogs, latency, residual errors, data requiring reconciliation, and recovery time. |

Total experiment duration is not just the fault hold window. It also includes baseline, application time, removal, and recovery. Record these milestones separately so command dispatch time is never confused with when the fault actually started or ended.

### 3.2 Short, sustained, and periodic durations

- **Short:** suitable for timeouts, transient connection errors, single-request drops, or small-scope restarts.
- **Sustained:** suitable for evaluating circuit breakers, retries, queue growth, backpressure, or sustaining degraded mode.
- **Periodic:** suitable for testing recurring intermittent faults, such as a flapping dependency or rolling instance restarts.

Too short a fault may end before the system collects enough signals or trips protection mechanisms. Too long a fault may exhaust queues, connections, or resources beyond necessary scope. Start with small durations, observe outcomes, then lengthen if the hypothesis requires.

### 3.3 Using TTL and automatic expiration

Every stateful or sustained fault injection should have a Time-To-Live (TTL) or equivalent cleanup mechanism. This prevents faults from lingering if the test controller crashes, the session disconnects, or operators forget to clear rules.

Illustrative configuration:

```yaml
experiment:
  id: REL-FAULT-021
  fault:
    type: dependency-latency
    target: inventory-api
    duration_seconds: 90
    ttl_seconds: 120
```

In this example, TTL exceeds hold duration to provide a buffer for removal. Production tooling must specify whether TTL starts at config creation or when impact begins, and which component removes the rule upon expiration.

Never rely solely on a manual cleanup command at the end of a script. Provide a removal path independent of the main control flow—such as expiring leases, self-revoking controllers, or idempotent cleanup hooks.

## 4. Bounding intensity

### 4.1 Intensity must have units

Intensity describes the severity of the injected fault. Each fault type uses specific metrics:

| Fault type | Intensity parameters | Example expression |
| --- | --- | --- |
| Network latency | Added delay and variance (jitter) | Add 150 ms one-way or round-trip per tool definition. |
| Packet loss | Percentage of packets dropped | 1% or 3% on selected network flow. |
| Dependency error | Percentage of requests receiving errors or timeouts | 5% of requests to a dependency return simulated errors. |
| CPU stress/throttle | CPU allocation or throttle time ratio | Cap a container at a defined CPU limit. |
| Memory pressure | Memory cap or generated pressure | Simulate a lower limit in a dedicated test environment. |
| Instance failure | Ratio or count of stopped instances | Stop one of four replicas in a test cell. |
| Slow response | Response latency distribution | 20% of requests receive +500 ms; remainder unchanged. |

Specify exactly where and in which direction parameters apply. For example, "150 ms latency" is ambiguous without stating one-way vs. round-trip, which two services it sits between, and whether jitter is included.

### 4.2 Stepping up intensity gradually

Do not start at maximum fault intensity. A safer approach steps up through observable increments:

1. **Low level:** verify injection tooling works and the system handles minor impact properly.
2. **Moderate level:** test timeouts, retries, fallbacks, circuit breakers, or traffic shifting.
3. **Approved high level:** verify protection limits and degraded behavior within target bounds.
4. **Remove and recover:** verify SLIs, queues, and data return to acceptable state.

Each step needs its own pass/stop criteria. Increase intensity only while the system remains within acceptable limits and evidence from the previous step is recorded. If a step hits a stop threshold, do not escalate further just to finish a test matrix.

### 4.3 Nominal intensity vs. observed intensity

A configured parameter does not guarantee that exact impact occurred. Setting 3% packet loss does not mean 3% of packets actually dropped if the filter attached to the wrong interface, traffic bypassed that path, or permissions blocked enforcement. Setting 200 ms latency also does not guarantee requests observe +200 ms if retries, caching, or earlier timeouts intervene.

Therefore, collect two evidence groups:

- **Injection evidence:** configuration accepted, target selector matched targets, controller reports active status, and start timestamp.
- **Effect evidence:** data-plane metrics or observations showing latency/loss/errors/CPU/instance state shifted within expected range.

Injection evidence without effect evidence does not prove the fault took effect. If effect evidence far exceeds configuration, halt and investigate because scope or intensity may be misbounded.

## 5. Bounding target count

### 5.1 Identifying concrete targets

Targets can be instances, pods, nodes, availability zones, dependencies, a slice of requests, or a test user cohort. Select targets per the hypothesis:

- To test load balancer ejection of an unhealthy instance: target one instance or a small replica fraction.
- To test losing a zone: select one zone in an environment built for zone tests and verify remaining capacity.
- To test per-request dependency errors: target only traffic from the caller to that specific dependency.
- To test per-tenant behavior: use a test tenant or explicitly tagged traffic.

Selectors should rely on stable, verifiable identifiers such as namespace, labels, service name, zone, or test tenant. Avoid overly broad selectors like "any pod containing api" unless you can prove it selects strictly intended targets.

### 5.2 Absolute counts vs. percentages

Record both counts and percentages where possible. "Affect 25% of replicas" means one instance in a four-replica system, versus 25 instances in a hundred-replica system. Those two scenarios have vastly different blast radii and spare capacities.

Example target matrix:

| Total replicas in test cell | Affected targets | Percentage | Question to verify |
| ---: | ---: | ---: | --- |
| 4 | 1 | 25% | Does the system tolerate losing one instance? |
| 4 | 2 | 50% | Is remaining capacity enough and within SLO? Run only with explicit approval. |
| 8 | 1 | 12.5% | Is single-instance impact properly isolated? |
| 8 | 2 | 25% | How do load balancing and redundancy behave? |

Percentages do not replace checking target placement. Two replicas in the same zone can cause a zone-level loss if selected carelessly. When testing failover, understand topology and failure domains rather than just counting instances.

### 5.3 Blast radius and concurrency limits

Blast radius is the scope of users, data, or components an experiment can impact. Target limits must account for:

- Remaining healthy replicas and spare capacity.
- Replica distribution across zones/nodes and shared dependencies.
- Fraction of traffic routed to targets.
- Isolation of test tenants, namespaces, or cells.
- Concurrent failures possible if a target fails to recover.

For multi-target tests, limit concurrent targets and proceed in small batches. Advance to the next batch only after clearing faults on the previous batch and confirming recovery. Do not fault all targets simultaneously if the hypothesis only requires testing part of a failure domain.

## 6. Combining duration, intensity, and target count in a matrix

All three parameters must be viewed together. The following illustrates a structured plan, not default thresholds:

| Stage | Fault hold duration | Intensity | Target count | Purpose |
| --- | ---: | --- | ---: | --- |
| A | 30 seconds | +50 ms latency | 1 pod of 6 replicas | Verify selector and effect metrics. |
| B | 60 seconds | +150 ms latency | 1 pod of 6 replicas | Test timeout budget and retries. |
| C | 90 seconds | 2% request errors | 1 dependency route in test cell | Test fallback and circuit breaker. |
| D | 60 seconds | Stop one replica | 1 of 6 replicas | Test failover and load redistribution. |
| Recovery | No fault | 0% fault | 0 targets | Reconcile backlogs, data, and SLIs post-removal. |

Do not combine multiple fault types at the outset before understanding each fault's individual impact. Simultaneously adding latency, packet loss, and stopping replicas spikes errors while obscuring which mechanism drove the outcome. Build combined scenarios only after testing faults individually, when realistic compound failures must be verified.

## 7. Controlled execution procedure

### 7.1 Before applying the fault

1. Confirm hypothesis, business flow, invariants, and relevant SLIs/SLOs.
2. Confirm environment, target selector, target count, and failure domains.
3. Check baseline: health, latency, error rate, traffic, queues, resources, and data state.
4. Define duration, intensity, ramp, concurrency, and TTL.
5. Confirm stop thresholds, owner, and rollback procedure.
6. Verify cleanup can run independently and repeat safely.

### 7.2 During fault application

- Record command dispatch time, controller confirmation time, and time effect was observed.
- Verify the actual selector matched only the planned target count.
- Track actual intensity using independent metrics or probes.
- Hold the fault strictly for the planned window; never extend without re-evaluation.
- Monitor SLIs, queues, retries, resources, instance states, and business invariants.
- Abort immediately if stop conditions trigger or actual scope exceeds plan.

### 7.3 Removing the fault and verifying recovery

1. Send the remove command or let TTL expire as designed.
2. Confirm the controller no longer reports active status and targets no longer hold fault rules.
3. Verify effect metrics return to baseline or normal state within expected time.
4. Verify new requests no longer suffer the fault; inspect the data plane rather than trusting controller status alone.
5. Monitor backlogs, retries, and pending transactions until processed or reconciled.
6. Check for missing/duplicated data and business invariants.
7. Record actual recovery time and compare against RTO/SLO.

Controller status showing "removed" is insufficient proof that the fault is gone. Rules may linger on another node, stale traffic may remain in flight, or slowed connections may still be open. Verify both control plane and data plane.

## 8. Stop conditions and safety mechanisms

Stop conditions must be defined before starting. Common threshold categories:

| Category | Example stop conditions |
| --- | --- |
| SLI/SLO | Error rate, p99, or correct transaction ratio breaches approved limits. |
| Capacity | CPU, memory, connection pools, or disk approach safety limits. |
| Queue | Queue depth, oldest message age, or consumer lag exceeds threshold. |
| Scope | Actual target count exceeds selector or planned blast radius. |
| Data | Missing records, duplicates, wrong payment states, or broken invariants detected. |
| Control | Controller loses heartbeat, cannot confirm status, or cleanup fails. |

A solid plan pairs automated stop conditions with an accountable owner. If the controller cannot verify fault state, abort the test and clean up via fallback procedures. Never keep increasing intensity when observability is lost.

Essential safety controls:

- **Mandatory TTL:** every fault has an automatic expiration.
- **Target allowlist:** select only targets inside approved environments or cells.
- **Concurrency cap:** restrict simultaneous faults or targets.
- **Kill switch:** explicit path to stop the test and remove faults.
- **Idempotent cleanup:** repeated remove calls always converge to a fault-free state.
- **Independent controller:** fault removal does not depend on the process or dependency under fault.
- **Audit trail:** record initiator, configuration, timestamps, targets, and state transitions.

## 9. Example: testing inventory dependency timeouts

Suppose checkout calls `inventory-api` to reserve stock. The hypothesis states that when the dependency slows down, checkout responds within its timeout budget, avoids holding workers indefinitely, and creates no duplicate orders on client retries.

A test plan in a staging cell might look like:

```yaml
experiment:
  id: REL-FAULT-021
  hypothesis: "Checkout handles slow inventory responses without duplicate orders"
  environment: staging
  target:
    service: inventory-api
    selector:
      namespace: reliability-test
      label: "experiment=REL-FAULT-021"
    max_targets: 1
  fault:
    type: latency
    added_latency_ms: 150
    jitter_ms: 20
    duration_seconds: 90
    ttl_seconds: 120
  stop_conditions:
    business_error_rate: "approved SLO threshold"
    queue_age: "approved service limit"
    target_count_exceeded: true
```

Values above are illustrative only. Before actual execution, determine the service's timeout budget, SLOs, and queue limits; never copy these as defaults for another environment.

**Evidence to collect:**

- Controller confirms exactly one target selected and fault active.
- Call-path metrics show inventory latency increased near the configured level; record discrepancies and actual distribution.
- Checkout stays within timeout budget, worker pool does not exhaust, and retries remain bounded.
- Retrying with the same idempotency key creates no duplicate orders or stock holds.
- After 90 seconds or TTL expiry, the fault is inactive and dependency latency returns to normal.
- Backlogs or queued requests finish processing; orders, stock, and events reconcile cleanly.

If the controller confirms removal yet metrics still show high latency, do not mark the test a pass. Investigate lingering rules, actual dependency slowdowns, network paths, and pre-removal in-flight requests.

## 10. Recording outcomes and classifying pass/fail

A fault injection report should record at minimum:

| Field | Contents |
| --- | --- |
| Experiment ID | Unique identifier for the run. |
| Hypothesis | Reliability behavior to verify. |
| Target plan/actual | Selector, planned target count, and actual target count. |
| Duration plan/actual | Planned window and actual effect start/end timestamps. |
| Intensity plan/actual | Configured parameters and observed impact magnitude. |
| Stop condition | Configured stop conditions and whether any triggered. |
| Recovery | Removal timestamp, confirmation effect ended, and recovery duration. |
| Evidence | Metrics, logs, traces, events, controller records, and reconciliation results. |
| Result | Pass, fail, or inconclusive, with rationale and measurement limitations. |

Outcome classification:

- **Pass:** fault applied within scope, sustained as planned, system upheld committed behavior, and recovered within limits.
- **Fail:** fault applied properly yet system breached SLOs, invariants, or committed recovery time.
- **Inconclusive:** unable to prove fault actually took effect, wrong selector, generator/controller lost observability, or insufficient data to determine outcome.

Never mark a test as pass solely because the injection command succeeded. Require evidence of effect, system behavior, and post-cleanup state.

## 11. Common errors

| Error | Consequence | Remedy |
| --- | --- | --- |
| Recording fault name without duration/intensity/targets | Impossible to reproduce or compare results. | Record all three bounds with units and selectors. |
| Holding faults too long | Can exhaust resources and cause outages beyond hypothesis. | Enforce timeboxes, TTLs, and stop conditions. |
| Configured intensity left unverified | False conclusion that the system survived the fault. | Measure effect independently on the data plane. |
| Selector matches too many targets | Blast radius exceeds expectations. | Use allowlists, max target caps, and pre-apply counts. |
| Escalating multiple parameters together | Impossible to isolate cause of observed outcomes. | Step gradually, isolating each fault before combining. |
| Skipping cleanup verification | Faults linger after tests finish. | Use TTLs, idempotent cleanup, and confirm effect cleared. |
| Checking only controller status | Control plane reports removed while data plane remains impaired. | Check metrics, probes, and live requests post-removal. |
| Skipping recovery phase | Misses residual backlogs, retries, or data discrepancies. | Monitor until SLIs and invariants return to valid states. |

## 12. Pre-run checklist

- [ ] Hypothesis, business flow, invariants, and SLIs/SLOs defined.
- [ ] Duration clearly specifies baseline, apply/ramp, hold, remove, and recovery.
- [ ] Intensity specifies units, direction, and stepped increments.
- [ ] Target count, selector, failure domain, and concurrency limits verified.
- [ ] TTL or auto-removal mechanism exists if controller/operator disconnects.
- [ ] Kill switch, stop conditions, and idempotent cleanup ready.
- [ ] Baseline and injection/effect evidence collected separately.
- [ ] During execution, actual scope and intensity stay within plan.
- [ ] After removal, data plane verified fault-free and system recovered.
- [ ] Backlogs, data, events, and business invariants reconciled.
- [ ] Report classifies pass/fail/inconclusive and saves all actual parameters.

## Conclusion

Fault injection must be bounded by duration, intensity, and target count so experiments generate verifiable evidence while keeping blast radius within defined limits. Start from hypotheses and SLOs, step up impact gradually, measure actual effects, enforce TTLs and stop conditions, and verify cleanup alongside data recovery. A run is valuable only when you know exactly where the fault applied, how hard it hit, how long it lasted, and how the system returned to a valid state.
