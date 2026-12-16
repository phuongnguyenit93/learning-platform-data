# Testing behavior during intermittent network instability and recovery

A service may run smoothly on a stable network yet exhibit severe issues when connectivity flaps: request timeouts, connection resets, fluctuating latency, retried messages, or severed sessions. Once the network stabilizes, the system still may not recover immediately. Connection pools may retain broken sockets, retries may continue piling on load, queues may hold backlogs, and some operations may remain in unknown states.

Reliability testing must observe the full sequence: the network begins degrading, flaps intermittently over an interval, stabilizes again, and the application recovers. This lesson focuses on how to test that behavior in the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, linking fault injection with SLIs/SLOs, continuous workloads, data correctness, and RTO/RPO recovery evidence.

## 1. Intermittent network degradation as a failure pattern

Intermittent network degradation is a condition where connectivity quality fluctuates unstably over a window of time. One request succeeds, the next times out, and a later one succeeds again even though the application did not change.

Common symptoms:

- **Packet loss:** a fraction of packets drop, causing retransmissions or request timeouts.
- **Elevated latency and jitter:** transfer times rise or swing sharply; identical requests finish with wildly different durations.
- **Connection reset/refused:** existing connections are closed or new connections are rejected.
- **Bandwidth throttling:** transfers slow down, especially for large payloads or high concurrency.
- **Brief network partitions:** two components temporarily lose communication even while both keep running.
- **Slow or failing DNS lookups:** clients cannot resolve endpoints or receive unusable answers.
- **One-way or asymmetric connectivity:** one direction works while responses fail to return properly.
- **Rerouting or path changes:** route shifts invalidate some existing connections.

These failure modes can occur individually or together. For instance, packet loss drives latency up; clients time out and retry; retries multiply open connections and pressure healthy services. Therefore, tests must define the exact injected fault and observe both direct effects and cascading chains.

## 2. Separating network stabilization from application recovery

When a network fault injector stops, that only means the fault-inducing condition was removed. The application may still be degraded:

- Sockets in connection pools are stale or peer-closed without client awareness.
- Waiting requests continue holding workers or connections until deadlines expire.
- Retry queues or message brokers hold backlogs.
- Circuit breakers remain Open or Half-open probing.
- DNS caches or service discovery have not refreshed new endpoints.
- Clients reconnect simultaneously, triggering a connection storm.
- Replicas or consumers have not caught up with data produced during disruption.
- Client requests timed out after server-side commit, leaving business outcomes unknown.

Hence, separate three milestones:

1. **Network restored:** latency, packet loss, routes, or reachability return within defined limits.
2. **Service restored:** user journeys and SLIs/SLOs return within thresholds; connection pools, breakers, and dependencies operate normally.
3. **Data recovered:** queued messages finish processing, replicas converge, committed operations are reconciled, and data invariants hold.

Never declare recovery based solely on successful pings or single-node health checks. Verify end-to-end requests and data once the network stabilizes.

## 3. Modeling an intermittent network experiment

A representative scenario needs distinct phases while maintaining the selected workload model to observe impact and recovery under load.

```mermaid
flowchart LR
    A[Baseline\nStable network] --> B[Degradation\nInject latency/loss/reset]
    B --> C[Intermittent\nToggle fault on schedule]
    C --> D[Network restored\nClear fault]
    D --> E[Application recovery\nReconnect, drain queues]
    E --> F[Verify\nSLIs/SLOs and data pass]
```

| Phase | Network condition | Workload | Evidence to collect |
|---|---|---|---|
| Baseline | Normal, no active fault | Steady representative load | Baseline latency, error rate, throughput, connections, queues, and data |
| Degradation | Planned latency, jitter, loss, or resets | Continue same load model | Actual fault telemetry, timeouts, retries, traces, and impact scope |
| Intermittent | Fault toggled or varied in scheduled cycles | Continue same load | Disconnection counts, per-burst durations, reconnect states, and SLI swings |
| Network restored | Fault removed; network returns to normal bounds | Continue same load | Network metrics and new connection outcomes |
| Application recovery | Application refreshes connections, clears in-flight work and backlogs | Continue same load | Connection pools, breakers, queue drain, throughput, and SLIs |
| Verify | Fault-free; state must remain stable | Sustain load through confirmation window | Sustained SLIs/SLOs, reconciled data, RTO/RPO, and no recurrence |

For intermittent faults, the Intermittent phase is especially critical. A single outage fails to simulate flapping connectivity, which triggers repeated cycles of reconnects and retries.

## 4. Specifying injected network variables

Fault injection must specify concrete parameters rather than simply stating "unstable network." Common variables:

| Variable | How to specify | Impact to observe |
|---|---|---|
| Latency | Added delay on request, response, or both directions | End-to-end latency, timeouts, and deadlines |
| Jitter | Variance around the target delay | p95/p99, sporadic timeouts, and retries |
| Packet loss | Percentage of packets dropped per window | Retransmissions, throughput, and connection resets |
| Bandwidth limit | Transmission rate cap | Payload transfer duration, queues, and saturation |
| Connection reset | Fraction of connections closed or resets at a chosen hop | Reconnects, stale pools, first-attempt errors, and retry outcomes |
| Interruption window | Full disconnection duration followed by restoration | Timeouts, pending requests, failover, and recovery |
| Fault cadence | On/off cycles, active duration, and rest interval | Reconnect storms, breaker oscillation, and client state |
| Direction/scope | Traffic direction, subnet, node, service, or targeted flow | Blast radius and failure asymmetry |

An example fault model might be: "Add 250 ms latency and 2% packet loss from checkout to inventory in 20-second bursts, 40 seconds off, repeated 5 times; all other checkout flows keep running." Numbers only illustrate specification structure; actual thresholds must derive from the system's network profile and SLOs.

Vary one variable on initial runs to isolate impact. Combine latency, loss, and resets later when testing interactions. Document the tool, injection point, interface/route, traffic direction, start/end timestamps, and system-side verification.

## 5. Timeouts, deadlines, and retries under flapping connectivity

A timeout caps how long one operation waits for a response. A deadline is the absolute cutoff by which the full journey may finish. If each service sets independent timeouts without propagating deadlines, downstream hops may keep executing after the client gave up.

Under intermittent connectivity, verify:

- Are connect timeouts and read/write timeouts tuned to the operation type?
- Do deadlines propagate across services and decrement by elapsed time?
- Are retries capped by attempt count and total duration, using backoff and jitter?
- Do retries apply only to retryable errors and safe operations?
- When request outcomes are unknown, do clients query status or reuse idempotency keys before resending?
- Do multiple clients reconnect/retry simultaneously when the network stabilizes?

Retries help survive brief glitches, yet unbounded retries pile load onto degraded networks or services. For writes, timeouts never prove the server did not commit. If a client resends an order creation request after a lost response, idempotency or status verification is required to avoid duplicate orders.

Measure both first-attempt outcomes and final outcomes. Recording only final post-retry successes hides failure counts, real user wait latency, and extra retry load.

## 6. Connection lifecycle and reconnects

Intermittent networks frequently expose bugs in connection lifecycle management. A socket may close at the server or network device before the client notices. Pools continue handing out that socket, failing only when sending or reading data.

Behaviors to verify:

- Clients detect broken connections and evict stale sockets from pools.
- New connections open under bounded concurrency without uncontrolled reconnect storms.
- Keepalives, health checks, or validation-on-borrow fit the network environment.
- DNS/service discovery refreshes when endpoints change without triggering lookup storms.
- TLS handshakes and authentication execute properly on new connections.
- Connection pools remain bounded and return to normal size post-fault.
- Clients close obsolete resources without leaking sockets, threads, or file descriptors across cycles.

Do not assume an open TCP connection guarantees application-level data exchange. Health checks must test the appropriate layer; a passing TCP connect does not prove database queries or business requests succeed.

## 7. Circuit breakers and state oscillation

Circuit breakers stop requests from hammering failing dependencies. Under intermittent networks, however, breakers can flap between Closed, Open, and Half-open if thresholds or probe windows are poorly tuned.

- **Closed:** requests pass through; the breaker monitors errors and latency.
- **Open:** calls are blocked or routed to fallbacks for a cooldown interval.
- **Half-open:** limited probe requests pass through to determine whether the dependency stabilized.

During tests, track state transition counts, probe counts, probe success ratios, elapsed time from network restoration to Closed, and user impact. If a breaker closes after a single successful response and trips open on the next loss burst, the system oscillates and creates erratic traffic surges.

Thresholds must balance fast detection against false positives. Evaluation windows, minimum request counts, Open durations, and Half-open probe limits must fit traffic volume. Fallbacks must also uphold invariants; never return fake success for a mutating operation whose outcome is unknown.

## 8. Sustaining workloads and measuring real load

In these tests, workloads should run continuously across baseline, intermittent bursts, and recovery when evaluating behavior under load. Pausing load during faults and resuming afterward misses reconnect storms, backlogs, and capacity to process queued work alongside new requests.

Record at minimum:

- Offered arrival rate or target concurrency.
- Actual sent requests and generator-side latency.
- Achieved throughput and rate of properly completed operations.
- Workload mix, payloads, tenant distribution, and data across each phase.
- Retry traffic, connection attempts, and in-flight/waiting requests.
- Queue depth and drain rate after network stabilization.

Under open-loop models, arrival rates stay independent of response time if generators have capacity. Under closed-loop models, throughput drops naturally as responses slow because virtual users wait. Choose the model matching target behavior and document how to interpret it. If generators fall behind schedule, load-bearing evidence may be invalid.

Do not inspect throughput alone. Whenever arrivals outpace completions, backlogs accumulate. Once the network stabilizes, the system needs spare capacity to drain backlogs alongside new traffic; if completion rate only matches arrival rate, existing backlogs never shrink.

## 9. SLIs/SLOs and signals to monitor

Select metrics by journey and failure mode, separating network quality from service quality.

| Category | Recommended metrics | Question to answer |
|---|---|---|
| Network | RTT, packet loss, retransmissions, jitter, connection resets, DNS latency | Did the fault actually occur and end? |
| Service | Request rate, error rate, timeouts, p95/p99, journey success rate | How severely were users impacted? |
| Client | Connect/read timeouts, retry counts, reconnect rate, pool size, stale connections | Did clients react properly within bounds? |
| Dependency | Latency, availability, breaker state, connection counts | Did failures cascade or stay isolated? |
| Capacity | CPU, memory, workers, connection pools, queue depth, achieved throughput | Did resources exhaust or backlogs build? |
| Data | Duplicates, missing writes, event lag, freshness, reconciliation mismatches | Did timeouts leave business state unknown or corrupt? |
| Recovery | Network restore, service restore, queue drain, data recovery times | Did layers recover within targets? |

SLIs must define numerator/denominator, how timeouts are counted, measurement windows, and grouping dimensions. Inspect critical tenants, regions, endpoints, and dependencies separately so localized failures are not hidden by global averages.

A request may fail at the network layer yet succeed via business-level retries. Report first-attempt errors, final outcomes, and end-to-end latency; user SLOs typically reflect final outcomes, while retry counts reveal internal cost and risk.

## 10. Verifying data correctness when responses drop

A critical hazard occurs when the server finishes processing yet the response drops on the wire. The client hits a timeout and cannot tell whether the operation committed. Resending without idempotency risks executing the operation twice.

Scenarios to verify:

- Every write carries an idempotency key or stable business identifier.
- Retries with the same key never create extra orders, payments, reservations, or duplicate-effect events.
- Clients can query transaction status when first-attempt outcomes are unknown.
- Acknowledged writes persist once the network or node recovers.
- Events are published/consumed per designed semantics; redeliveries create zero duplicate side effects.
- Read-after-write and freshness guarantees hold per contract once connectivity returns.

Reconcile against authoritative stores using keys such as `request_id`, `transaction_id`, `idempotency_key`, or `event_id`. Counting total rows alone can miss a lost record offset by a duplicate record.

## 11. Pinpointing recovery milestones and RTO/RPO

In intermittent network scenarios, record these timestamps separately:

1. `fault_started`: latency/loss/reset injection starts.
2. `first_impact`: first request or SLI shows impact.
3. `intermittent_window_ended`: final fault burst ends.
4. `network_restored`: network metrics return within bounds.
5. `service_restored`: journeys and SLIs/SLOs return to steady thresholds.
6. `backlog_drained`: queues and pending tasks finish processing per policy.
7. `data_reconciled`: data reconciliation finishes and invariants pass.

**RTO (Recovery Time Objective)** must tie to the milestone where service meets contractual recovery, not merely `network_restored`. If SLIs only recover after reconnects and queue draining, those steps belong inside RTO per agreed definitions.

**RPO (Recovery Point Objective)** is verified by comparing pre-incident acknowledged data against consistent post-recovery state. With flapping networks, risks concentrate in unknown-outcome operations, unacknowledged events, or asymmetric writes awaiting sync.

If the service resumes while queued messages remain, report service restoration and data recovery separately. Never merge them when contracts require proving both.

## 12. Defining PASS, FAIL, and INCONCLUSIVE criteria

- **PASS:** fault injection is verified; workload meets targets; mandatory SLIs/SLOs and invariants hold; after network stabilization, the application recovers within targets; queues and data reconcile cleanly.
- **FAIL:** faults were properly injected and verified violations occurred—such as blast radius breaches, retry storms, duplicate/lost transactions, p99 failing to return to SLO, or missed RTO/RPO.
- **INCONCLUSIVE:** injector failed to enforce the planned network profile, load generators fell short of target load, key telemetry is missing, or no authoritative source exists for reconciliation—with no other confirmed mandatory violations.

If an acknowledged transaction is lost with independent evidence, the run is FAIL even if some network metrics or traces are missing. If telemetry and injectors provide no proof the fault happened, never mark PASS simply because users reported no errors.

## 13. Stop conditions and blast radius limits

Before running, scope faults to designated environments, nodes, routes, tenants, or flows. Define kill switches and stop conditions such as:

- Faults spill outside test scope or impact non-test traffic.
- Error rates, latency, queues, CPU, memory, or connections cross safety thresholds.
- Data loss, duplicate transactions, split-brain, or tenant isolation breaches occur.
- The fault injector targets the wrong interface, route, or dependency.
- Load generators or telemetry pipelines become unreliable.
- The network fails to recover within test bounds or threatens shared infrastructure.

When aborting, clear faults per runbook, verify network restoration, and inspect service and data states before releasing the environment. Record abort timestamps and reasons. A safety abort does not automatically prove recovery succeeded.

## 14. Practical example: checkout across multiple packet loss bursts

Suppose checkout calls inventory and payment over an internal network. The team wants to prove brief packet loss bursts neither break retry limits nor create duplicate transactions, and that the system stabilizes once the network recovers.

**Preparation:** seed isolated test data, pick a checkout request flow and an independent read flow not touching payment. Fix arrival rates and workload mix. Record transaction IDs and idempotency keys for reconciliation.

**Baseline:** run the workload on a healthy network; record p50/p95/p99, error rates, connection pools, retries, throughput, and data baselines.

**Intermittent fault:** inject packet loss and latency across scheduled on/off cycles while sustaining the workload. Confirm via network metrics and traces that faults took effect; track reconnects, retries, timeouts, breakers, and independent journeys.

**Network recovery:** remove faults while sustaining the workload. Watch clients evict stale sockets, pools open new connections within bounds, breakers transition smoothly, and new requests finish within limits.

**Data verification:** reconcile transaction IDs and idempotency keys. Verify zero duplicate payments/checkouts, durability of all acknowledged writes, complete event processing, and drained queues.

**Conclusion:** PASS if faults are verified, SLIs/SLOs and invariants hold, and service/data recover within targets. FAIL on retry storms, excessive blast radius, corrupted data, or missed recovery targets. INCONCLUSIVE if fault profiles or workloads fell short without enough evidence to judge.

## 15. Intermittent network test scenario template

The template below specifies faults, workloads, recovery phases, and evidence. Replace placeholders with service-owner-approved values.

```yaml
network_reliability_experiment:
  experiment_id: checkout-intermittent-network-01
  journey: checkout
  scope:
    environment: isolated-reliability-test
    source: checkout-service
    destination: inventory-service
  workload:
    model: open_loop
    arrival_rate: approved_rate
    mix: approved_workload_mix
    continue_during_fault: true
    continue_during_recovery: true
  network_fault:
    type:
      - latency
      - packet_loss
      - connection_reset
    profile: approved_intermittent_schedule
    direction: request_and_response_as_defined
    duration: approved_window
    fault_id: network-fault-01
  expected_behavior:
    - bounded_retry_and_reconnect
    - deadline_is_respected
    - no_duplicate_business_operation
    - unrelated_journeys_remain_within_slo
  measurements:
    - network_rtt_and_packet_loss
    - connection_reset_and_reconnect_rate
    - first_attempt_and_final_error_rate
    - end_to_end_p99
    - connection_pool_and_queue_depth
    - transaction_reconciliation
  recovery:
    network_restore_target: approved_target
    service_rto: approved_rto
    data_rpo: approved_rpo
    verify_stability_window: approved_window
  stop_conditions:
    - out_of_scope_impact
    - data_integrity_violation
    - safety_threshold_exceeded
```

## 16. Common mistakes

- **Testing only a single outage.** Misses bugs from repeated disconnect/reconnect cycles and oscillating client states.
- **Treating ping success as recovery.** Must verify end-to-end requests, dependencies, queues, and data.
- **Pausing workloads during fault or recovery phases.** Hides retry storms, backlogs, and recovery capacity under load.
- **Retrying every error without limits.** Amplifies traffic and triggers reconnect storms.
- **Failing to separate first-attempt errors from final outcomes.** Successful retries mask latency and failure counts.
- **Ignoring stale connections.** The network recovered while pools still hand out broken sockets.
- **Omitting idempotency on mutating requests.** Lost responses cause duplicate operations upon client retry.
- **Measuring only network metrics.** Healthy links do not prove service SLIs/SLOs recovered.
- **Skipping data and backlog reconciliation.** Pending events, lost writes, or lagging replicas can linger undetected.
- **Omitting stop conditions.** Faults can spill beyond test scope.

Testing behavior during intermittent network instability and recovery must span the full path from fault onset through stabilization. When faults are quantified, workloads remain active, retries and reconnects are bounded, SLIs/SLOs are measured continuously, and data is reconciled, teams can prove systems withstand flaky connectivity, recover cleanly once links stabilize, and preserve business state within RTO/RPO objectives.
