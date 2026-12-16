# Measuring Recovery Capability When a Dependency Comes Back Online

A dependency may already be returning successful health checks while the dependent service has still not recovered. Connection pools may hold stale sockets, circuit breakers may not yet pass requests through, retry queues may be growing, DNS caches may not have refreshed, consumers may not have drained backlogs, or a freshly restarted dependency may immediately get overloaded by simultaneous requests. Therefore, the moment a dependency reports healthy does not mean business journeys have returned to normal.

Reliability testing must measure the entire interval from when the dependency recovers until the calling service succeeds stably, backlogs drain, data converges, and SLIs/SLOs return to target. Tests must keep workloads running across both outage and recovery to detect retry storms, connection storms, cold cache starts, and errors surfacing right after the dependency reopens.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, within the timeouts and retries scope. It focuses on measuring end-to-end recovery, distinguishing health from readiness, designing retries/backoff, observing circuit breakers and connection pools, inspecting backlogs, verifying invariants, and evaluating RTO/SLOs once a dependency comes back online.

## 1. Dependency Healthy Does Not Mean the Service Has Recovered

When a dependency begins returning successful responses, multiple layers in the system still need time to stabilize:

- Health monitors need enough successful probes to confirm state.
- Circuit breakers may be OPEN and need to transition through HALF_OPEN before allowing normal traffic.
- Clients must evict stale connections, refresh DNS, or establish new TLS/sessions.
- Retry schedulers must wait for backoffs to expire and redistribute operations.
- Queues/consumers must drain backlogs accumulated during the outage.
- Caches may be cold or missing data after restarts/failovers.
- Autoscalers may need to add capacity; new workers need warm-up and dependency connections.
- A freshly recovered dependency may still have constrained capacity due to replay, recovery, or compaction.

Accordingly, reports must separate **dependency recovery** from **service recovery** and **business recovery**.

| State | Meaning | Appropriate Evidence |
|---|---|---|
| Dependency responding | Endpoint begins returning responses | Synthetic probes/transactions and dependency metrics |
| Dependency stable | Dependency sustains success, latency, and capacity within a confirmation window | Success rate, p99, saturation, and error budget |
| Client path restored | Caller establishes connections and succeeds on calls | Client-side traces, connection pools, and request results |
| Service SLI restored | Service journeys meet SLOs again | End-to-end synthetic/user-facing SLIs |
| Backlog recovered | Accumulated work has drained to target thresholds | Queue depth, oldest age, consumer lag |
| Data reconciled | Operations and final data satisfy invariants | Operation ledger, event/transaction IDs, and reconciliation |

Do not rely on a single TCP or HTTP `/health` probe as sole proof. Probes may take a different network path, perform no business operations, or fail to represent the caller's actual permissions, connection pools, and payloads.

## 2. Defining Recovery Objectives Before Running Tests

A test can measure several distinct durations. Before running, clearly define start points, end points, and stability conditions for each measurement.

Common durations:

- `T_dependency_detected`: from when the dependency starts failing until the caller/monitor detects it.
- `T_dependency_healthy`: from when the fault is removed until the dependency satisfies its health predicate.
- `T_client_reconnected`: from dependency recovery until the client path establishes usable connections.
- `T_first_success`: from dependency recovery until the first successful response of a representative operation.
- `T_stable_success`: from dependency recovery until success rate/latency continuously meet thresholds across a confirmation window.
- `T_backlog_drain`: from dependency recovery until backlogs drop to target thresholds.
- `T_data_converged`: from dependency recovery until replicas/read models satisfy consistency predicates.
- `T_business_recovered`: from fault onset or end per contract until business journeys regain SLOs and invariants.

Example:

\[
T_{stable\_success} = t_{SLI\_stable} - t_{dependency\_restored}
\]

If measuring RTO, explicitly state when RTO starts. It can be measured from fault onset until business journey recovery, whereas `T_stable_success` only measures from when the dependency is confirmed back online. The two metrics answer different questions.

### 2.1. Stability Confirmation Window

A single successful response may be luck or simply hit one healthy replica. Define a representative stability window—such as a duration or consecutive operation count—where:

- Success rate meets threshold.
- p95/p99 latency stays within target.
- Error/timeout/retry rates do not spike abnormally.
- Connection pools show no abnormal pending requests.
- Queue age/backlogs decline as planned.
- Dependency avoids saturation from recovery traffic.

Never pick the window after seeing results. Thresholds and durations must be approved against SLOs and business deadlines beforehand.

## 3. Establishing a Consistency Contract for Recovery

Before retrying operations or draining backlogs, determine which outcomes already committed and which remain unclear.

The contract should state:

- At what point the dependency confirms an operation.
- Whether caller timeouts can occur after the dependency already committed.
- Whether operations carry stable idempotency keys or request identities.
- Whether retries can create duplicate side effects.
- Whether queue ACKs/offsets commit before or after durable side effects.
- Which operations can be replayed and which require reconciliation.
- Which data must converge post-recovery and within what deadline.

A timed-out request does not prove the dependency never processed it. If the server committed while the response was lost, retrying with a new ID can create a second transaction. For operations with side effects, use stable idempotency keys and query status before resending when outcomes are unclear.

Operation classification in tests:

| State | Meaning | Handling |
|---|---|---|
| Confirmed success | Proof of commit/successful response exists | Do not replay as a new operation |
| Confirmed rejected | Proof of rejection before side effects exists | Can retry per policy if transient error |
| Timeout/unknown | Caller does not know whether dependency committed | Look up by operation ID/idempotency key |
| Queued | Durably saved for later processing | Preserve ordering and replay per policy |
| In-flight | Processing when dependency failed | Determine commit/rollback before retrying |
| Dead-lettered | Exceeded retry policy or unhandleable error | Analyze and replay in a controlled manner |

## 4. Stages of Dependency Recovery

A dependency may recover across multiple stages. Measuring each stage separately helps locate bottlenecks.

1. **Fault removal:** fault injector stops acting or dependency is restored.
2. **Process/service startup:** processes, listeners, or nodes start up.
3. **Internal recovery:** databases replay logs, brokers recover partitions, caches load state, or services finish migrations/recovery.
4. **Health confirmation:** probes verify the dependency meets basic conditions.
5. **Capacity stabilization:** CPU, memory, disk, connections, and queues return to safe zones.
6. **Client reconnect:** callers evict broken connections, refresh DNS/discovery, and open new connections.
7. **Traffic admission:** circuit breakers or routing ramp up traffic gradually.
8. **Retry/backlog replay:** accumulated operations are resent and processed.
9. **Data convergence:** replicas, consumers, and read models catch up.
10. **Business SLI restoration:** journeys regain stable SLOs.

Not every dependency exhibits all ten stages, yet reports should document whichever steps apply. A database may respond to pings before recovery replay completes; a broker may accept connections before partition leaders stabilize.

## 5. Retries Right When a Dependency Comes Back Online

Retries help handle transient errors, but if all callers retry immediately upon dependency recovery, request volume can spike sharply. A dependency barely out of an outage gets overloaded again and drops back into another failure cycle.

A retry policy should specify:

- Which error types are retryable vs. non-retryable.
- Maximum attempts or retry budgets per operation/time window.
- Exponential backoff and jitter.
- Per-attempt timeout and end-to-end deadline.
- Idempotency semantics.
- Which layer retries: client, service, queue consumer, or gateway.
- Stop-retry conditions and dead-letter policies.
- How attempt counts and final outcomes are observed.

Do not retry all 4xx errors, validation errors, or permanent business errors. Retrying unrecoverable errors increases load without improving success probability.

### 5.1. Exponential Backoff and Jitter

A policy typically increases wait time with attempt counts up to a cap:

\[
delay_n = \min(cap, base \times 2^n)
\]

Add jitter so callers do not wake up simultaneously. For example, full jitter:

\[
sleep_n \sim Uniform(0, delay_n)
\]

Formulas are models; check exact library semantics. If all instances use identical backoff without jitter, thousands of requests can retry in lockstep, creating a thundering herd.

### 5.2. Retry Budgets and Multi-Layer Bounds

If a request retries at multiple layers, downstream calls can multiply. For example, three layers each allowing three attempts can create far more calls than expected. Define an end-to-end budget and avoid uncoordinated duplicate retries across client, gateway, service, and queue.

A retry budget can bound:

- Extra attempts over total requests.
- Retry ratio relative to new requests.
- Concurrent retries.
- Operations awaiting retry.
- Maximum time an operation is held before expiring its deadline.

When budget runs out, return a controlled error, persist the operation into a durable queue if appropriate, or switch to degraded mode. Never allow infinite retries.

## 6. Circuit Breakers and Half-Open Recovery

Circuit breakers typically have three states:

- **CLOSED:** requests pass through; failures are recorded.
- **OPEN:** requests are blocked or fail-fast while the dependency is unhealthy.
- **HALF_OPEN:** admits a limited number of probes/operations to verify the dependency has recovered.

Right as a dependency returns, half-open prevents unleashing full traffic immediately. If enough probes succeed per criteria, the breaker closes; if they fail, it returns to OPEN per policy.

Areas to test:

- Breaker trip conditions: failure ratio, consecutive errors, slow calls, or measurement window.
- Open duration and retry-time calculation.
- Number of probes permitted in HALF_OPEN.
- Whether probes represent real business operations or merely TCP/health checks.
- Whether the breaker reopens properly if probes fail.
- Whether traffic ramps up or floods simultaneously once the breaker closes.
- Whether multiple instances hold independent or shared breaker state.

If every instance independently opens a breaker and switches to HALF_OPEN together, aggregate probes can exceed dependency capacity. Measure aggregate probe rates across the entire fleet.

## 7. Connection Pools, DNS, and Client State Post-Recovery

Dependency recovery does not automatically make all client connections valid. Reasons callers continue failing:

- Connections were closed remotely while the pool still treats them as idle/valid.
- DNS records or service discovery caches still point to old endpoints.
- TLS sessions/certificates or connection auth need refreshing.
- Keep-alive and maximum connection age are mismatched.
- Clients fail to reconnect after network resets.
- Pools are exhausted because stale connections were never returned or requests still hold leases.
- Client-side timeouts are too short for dependency warm-up.

Measure metrics:

- Active/idle/pending connections.
- Connection acquire wait and timeouts.
- Connect/TLS handshake latencies.
- Stale connection failures and reconnect counts.
- DNS lookup/cache age and endpoint changes.
- Connection creation rate and pool evictions.
- Request retries per endpoint/instance.

Do not simply restart all clients to turn dashboards green. Tests must prove connection validation, eviction, DNS refresh, and reconnect mechanisms work per policy. Restarting may be an approved recovery step, yet its impact and duration must be recorded.

## 8. Draining Backlogs When Dependencies Return

During an outage, work accumulates in queues, retry stores, outboxes, or client buffers. Once the dependency comes back online, the system must process new requests concurrently with the backlog.

If initial backlog is \(B\), processing rate is \(\mu\), and new arrival rate is \(\lambda\), under steady conditions with \(\mu\) greater than \(\lambda\), drain time is approximately:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

This is a simple approximation. Reality also depends on concurrency, payloads, retries, partition skew, rate limits, and time-varying capacity. If \(\mu\) does not exceed \(\lambda\), the backlog cannot drain sustainably.

Measure:

- Queue depth and oldest message age.
- Enqueue rate, processing rate, and successful completion rate.
- Retry/dead-letter counts and redeliveries.
- Consumer concurrency and dependency capacity.
- Backlog per partition/tenant to detect skew.
- When queues begin shrinking and reach target thresholds.
- Counts of replayed, completed, discarded, or manually escalated operations.

Do not treat zero queue depth as complete proof. Messages may have been dead-lettered, dropped, or wrongly ACKed. Reconcile IDs and final business states.

## 9. Avoiding Thundering Herds and Retry Storms

After an outage, large numbers of clients may wake up, reconnect, and retry together. This triggers:

- Connection storms and TLS handshake spikes.
- CPU spikes from authentication, parsing, and JIT/cold caches.
- Simultaneous contention on database pools and broker connections.
- Retries slowing down new requests, creating further timeouts and retries.
- Queues growing faster than drain rates.
- Autoscalers launching new instances that each open additional connections.

Risk mitigations:

- Exponential backoff with jitter.
- Retry budgets and concurrency caps.
- Half-open circuit breakers with bounded probes.
- Gradual traffic ramp-up or token buckets.
- Bounded connection pool warm-up.
- Admission control and load shedding for non-essential operations.
- Capping simultaneous consumer/worker scale-up.
- Prioritizing operations by business criticality and deadlines.
- Separating recovery traffic from new requests in metrics and capacity plans.

Tests must measure both total request rate and the breakdown of new/retry/probe requests. Looking at aggregate QPS alone can hide load generated by recovery.

## 10. Keeping Workloads Running Across Outage and Recovery

To measure realistic recovery, the workload generator should keep running across defined phases. Split each run into:

1. Pre-outage baseline.
2. Fault onset and error detection.
3. Dependency unavailable.
4. Dependency just restored.
5. Client reconnect/circuit half-open.
6. Retries and backlog replay.
7. SLIs stabilizing again.
8. Post-recovery steady state.

Record offered load and achieved throughput separately. With open-loop models, the generator keeps emitting at the configured arrival rate, exposing queueing and timeouts. With closed-loop models, record concurrency and response time because throughput drops automatically as the service slows.

If workloads were paused during the outage to protect the dependency, the report must explicitly note this. Upon resuming, measure the resulting burst and never count paused time as dependency recovery time.

## 11. Designing Fault Scenarios for Dependency Recovery

A good test does not only simulate a completely dead dependency. Many dependencies recover partially or flap.

| Scenario | Conditions | Questions to Answer |
|---|---|---|
| Hard outage then restore | Dependency unresponsive for a window then returns | How long does the caller take to stabilize? |
| Partial recovery | Only some replicas/endpoints are healthy | Does routing avoid broken nodes and balance load properly? |
| Slow recovery | Dependency responds yet latency is high | Do breakers/retries amplify load? |
| Flapping | Alternating healthy/unhealthy | Do breakers and health monitors oscillate into a retry storm? |
| Capacity-limited recovery | Dependency is healthy yet handles only partial peak load | Do traffic ramp-up and admission control protect the dependency? |
| Connection reset | Server restart invalidates old sockets | Does the pool evict stale connections and reconnect? |
| DNS/service discovery change | Endpoints change upon recovery | Do clients refresh records and stop calling old endpoints? |
| Queue backlog | Work builds up during outage | Does backlog drain faster than new work arrives? |
| Auth/TLS recovery | Credentials/sessions/certificates refreshed | Do clients establish valid sessions post-recovery? |

Fault injectors must be verified independently. If a scenario expects a partial outage while all endpoints stay healthy, results fail to prove the behavior under test.

## 12. Metrics and Logs to Collect

### 12.1. Dependency Metrics

- Health/readiness per endpoint and replica.
- Request success/error/timeout rates.
- p50/p95/p99 latency and saturation.
- Connection counts, accept rates, pool usage, and rejected connections.
- CPU, memory, threads/workers, disk/network, and queues.
- Database connections/transactions, broker leaders/consumers, and cache hits/misses where relevant.

### 12.2. Caller/Retry Metrics

- Retry attempts by operation and attempt number.
- Retry budget consumed/exhausted.
- Backoff durations and scheduled retry counts.
- Circuit breaker state transitions and half-open probe results.
- Client connect/TLS/DNS latencies.
- Pool active/idle/pending/acquire timeouts.
- Timeouts/cancellations and in-flight request counts.
- Success rates by first attempt vs. eventual success.

### 12.3. Recovery/Business Metrics

- Time to first successful request.
- Time to stable success rate and latency.
- Queue depth/oldest age and drain duration.
- Operations completed/unknown/dead-lettered.
- Data reconciliation and duplicate/missing side effects.
- SLI/SLO burn across outage and recovery windows.
- RTO per end-to-end predicate.

Every event should carry `test_run_id`, `scenario_id`, `fault_id`, `operation_id`, `attempt_id`, `trace_id`, and dependency endpoint/instance. Use unified clock sources or record clock skew; never infer distributed ordering solely from unsynchronized timestamps.

## 13. Defining SLIs/SLOs for Recovery

SLIs must reflect both first attempts and final outcomes:

| SLI | How to Measure | Meaning |
|---|---|---|
| First-attempt success | Operations succeeding on first try / total operations | Direct caller disruption level |
| Eventual operation success | Operations completing within deadline / total operations | Capability of retry/recovery to finish work |
| Retry amplification | Total downstream attempts / logical operations | Extra load generated by retries |
| Time to stable success | From dependency restored until SLIs stabilize | Caller path recovery time |
| Backlog drain time | From restore until queue meets target threshold | Capability to clear accumulated work |
| Data convergence time | From restore until consistency predicate holds | Time for read models/replicas to catch up |
| Duplicate/lost operations | Operations duplicated/lost per invariants | Correctness and durability |

SLOs must state denominators, windows, deadlines, and operation types. Illustrative example: 99% of retryable operations must finish within 30 seconds after dependency restoration; p99 for new requests returns to target within 2 minutes; backlog drains within 5 minutes; zero duplicate side effects. These are examples only, not defaults for every service.

Do not measure only eventual success rate. An operation taking 10 minutes of retries might eventually succeed yet still breach its business deadline. Report first-attempt success, eventual success, and completion-within-deadline separately.

## 14. Distinguishing Recovery Times from RTO/RPO

These measurements are related but do not replace one another:

- **Dependency recovery time:** dependency meets its health/capacity predicate again.
- **Client path recovery time:** caller establishes connections and executes operations stably.
- **Backlog drain time:** accumulated work drains to target thresholds.
- **Data convergence time:** replicas/read models satisfy consistency predicates.
- **RTO:** maximum time for the journey/service to return to acceptable operation per contract.
- **RPO:** maximum acceptable data loss per recovery contract.

Example: dependency recovers in 40 seconds, client path succeeds stably in 55 seconds, backlog drains in 4 minutes, and read models converge in 6 minutes. If business RTO ends when new requests regain SLOs, RTO may be 55 seconds; if the contract requires backlogs and read models to finish too, the RTO end predicate arrives later. Cite the contract rather than cherry-picking a convenient milestone.

RPO requires reconciling ACKed operations, published events, and data states post-recovery. Never infer RPO from retry durations or queue drain times.

## 15. Step-by-Step Test Design

A practical workflow:

1. **Lock hypothesis:** state dependency, outage type, workload, expected behavior, and recovery objectives.
2. **Define contract:** consistency, idempotency, retryable errors, SLOs, RTO/RPO, and invariants.
3. **Prepare topology:** dependency versions, replicas, endpoints, routing, pools, circuit breakers, and queues.
4. **Prepare workload:** request mix, arrival rate, concurrency, datasets, operation IDs, and generator capacity.
5. **Establish baseline:** measure SLIs, dependency capacity, pools, retries, and queues pre-fault.
6. **Inject fault:** induce outage/partial/slow/flapping per plan; verify actual fault state.
7. **Sustain workload:** continue requests per profile; record first-attempt failures, timeouts, and retries.
8. **Restore dependency:** clear fault; record health, capacity, and endpoint state.
9. **Observe caller recovery:** half-open circuits, reconnects, DNS refreshes, retries, and stable success.
10. **Track backlogs:** measure processing rates, oldest age, queue drain, and saturation.
11. **Reconcile data:** look up unknown operations, verify idempotency, and check invariants.
12. **Evaluate:** compute recovery durations, SLIs/SLOs, RTO/RPO, and classify PASS/FAIL/INCONCLUSIVE.
13. **Archive evidence:** manifests, timelines, logs, metrics, traces, fault events, and reconciliation records.

Do not run multiple concurrent faults when the goal is isolating root cause for one dependency. Compound failures require separate hypotheses and acceptance criteria.

## 16. Practical Example: Inventory API Recovering After an Outage

An Order Service calls an Inventory API to reserve stock. During an outage, the service persists some operations to a durable queue and retries safe operations by idempotency key.

**Hypothesis:** once the Inventory API comes back online, circuit breakers transition to bounded HALF_OPEN, callers reconnect successfully, retries create no duplicate reservations, and backlogs drain within recovery objectives while new requests continue being served.

**Preparation:** record Inventory API versions, topology, client pools, timeouts, retry policies, breaker thresholds, queue configs, workload profile, and operation ledger. Each reservation has an order ID and stable idempotency key.

**Baseline:** run steady workload; measure first-attempt success, p99, pool usage, queue depth, and Inventory capacity.

**Fault:** make Inventory API return timeouts for 90 seconds. Verify callers time out, breakers trip open, and operations are classified properly. Workload continues at the approved arrival rate.

**Recovery:** clear the fault while initially capping dependency capacity below peak. Observe health, half-open probes, connection creation, retry rates, and backlogs. Then ramp capacity per plan.

**Reconciliation:** measure time to first success, stable success, backlog drain, and data convergence. Look up timed-out/unknown operations by idempotency key; confirm each order has exactly one reservation and zero lost operations.

**Conclusion:** PASS when SLIs/SLOs and recovery objectives are met, retry amplification stays in budget, backlogs drain, and invariants hold. If health endpoints turn green while callers keep hitting stale connections or retry storms overload Inventory, the test FAILS acceptance criteria.

## 17. Dependency Recovery Measurement Plan Template

```yaml
dependency_recovery_experiment:
  experiment_id: inventory-api-recovery-under-load-01
  dependency:
    service: inventory_api
    endpoint_scope: approved_test_endpoints
    health_predicate: approved_health_and_capacity_check
  contract:
    retryable_errors:
      - timeout
      - selected_transient_5xx
    idempotency_key: stable_per_business_operation
    rto_target: approved_duration
    backlog_drain_target: approved_duration
    invariants:
      - no_duplicate_reservation
      - no_lost_acknowledged_operation
      - final_inventory_state_valid
  caller:
    timeout_policy: approved_deadline
    retry_policy: bounded_exponential_backoff_with_jitter
    retry_budget: approved_budget
    circuit_breaker: bounded_half_open_probes
    connection_pool: approved_limits
  workload:
    model: open_loop
    offered_rate: approved_rate
    request_mix: approved_mix
    continue_during_outage: true
    continue_during_recovery: true
  fault:
    type: dependency_timeout_then_restore
    fault_id: inventory-outage-01
    duration: approved_window
    recovery_capacity_ramp: approved_schedule
  measurements:
    - dependency_health_and_capacity
    - first_attempt_and_eventual_success
    - retry_amplification_and_budget
    - circuit_state_and_probe_result
    - connection_reconnect_and_pool_wait
    - time_to_first_success
    - time_to_stable_success
    - backlog_depth_oldest_age_and_drain_time
    - data_convergence_and_invariant_results
  acceptance:
    stable_sli_within_target: true
    retry_within_budget: true
    backlog_drained_within_target: true
    all_invariants_pass: true
  stop_conditions:
    - dependency_safety_threshold_exceeded
    - retry_storm_detected
    - duplicate_irreversible_side_effect
    - out_of_scope_impact
```

Replace `approved_*` values with actual contracts, capacities, and SLOs. This template is not a default production configuration.

## 18. PASS, FAIL, and INCONCLUSIVE

**PASS** when:

- Fault and dependency recovery timestamps are independently verified.
- Workload meets targets and continues across recovery per plan.
- Dependency satisfies defined health/capacity predicates.
- Client reconnects, circuit breakers, and retries behave per policy.
- Retry amplification and probe traffic remain within budget.
- SLIs/SLOs recover within time limits; backlogs drain and data converges per targets.
- ACKed operations are preserved; unknown operations are reconciled.
- Zero duplicate side effects or invariant violations occur.
- Artifacts suffice to reconstruct timelines and compute recovery durations.

**FAIL** when:

- Dependency is healthy yet caller path fails to recover within objectives.
- Retry storms/connection storms degrade the dependency again.
- Circuit breakers close prematurely or half-open probes exceed capacity.
- Backlogs fail to shrink because processing rate never exceeds arrival rate.
- ACKed operations are lost, side effects duplicate, or data fails to converge.
- SLIs/SLOs or RTO fail contract targets.

**INCONCLUSIVE** when faults were unverified, workload generators fell short, telemetry is missing, no operation ledger exists for reconciliation, or health predicates do not reflect real dependency paths—with no other mandatory violation confirmed.

Never conclude PASS just because health endpoints turned green or one probe request succeeded. Verify stable service paths, backlogs, and final data.

## 19. Stop Conditions and Safety

Recovery tests can re-overload a freshly restored dependency. Lock down stop conditions before running:

- Dependency error/latency/saturation breaches stop thresholds.
- Retry amplification or concurrent retries exceed budgets.
- Backlogs/oldest age exceed capacity or retention limits.
- Irreversible duplicate side effects occur.
- ACKed operations show signs of loss or state corruption.
- Fault spills outside test endpoints/namespaces.
- Load generators or telemetry lose measurement reliability.
- Inability to clear faults or roll back recovery schedules safely.

Upon stopping, throttle or halt recovery traffic per runbook, preserve operation ledgers and fault timelines, protect the dependency, and run reconciliation. Never purge queues or reset retry states merely to make backlogs vanish before determining data impact.

## 20. Common Mistakes

- **Using health checks as the end time.** The dependency may be healthy while callers have not reconnected or backlogs have not drained.
- **Measuring only the first successful request.** One success does not prove SLIs stabilized.
- **Retrying all errors.** Permanent and business errors do not heal via retries.
- **Skipping jitter.** Callers retry simultaneously and trigger a thundering herd.
- **Retrying at multiple layers.** Attempt counts multiply unexpectedly.
- **Skipping idempotency.** Post-commit timeouts can create duplicate side effects.
- **Closing breakers fleet-wide at once.** Probe/traffic bursts can overload the dependency.
- **Measuring only queue depth.** Misses oldest age, DLQs, and lost operations.
- **Pausing workloads during recovery.** Fails to measure backlog processing alongside new traffic.
- **Confusing dependency recovery time with business RTO.** Picks the wrong recovery endpoint.
- **Failing to check capacity after dependency restarts.** Dependency may be up yet unable to bear peak load.
- **Skipping reconciliation of unknown operations.** Retries can lose or duplicate business intents.

Measuring recovery capability when a dependency comes back online requires observing the entire path from dependency health to stable caller success, backlog drain, and data convergence. Bounded retries, backoff with jitter, half-open circuit breakers, connection refreshes, and admission control prevent recovery from triggering another outage. When workloads continue through recovery and operations are reconciled using IDs and invariants, teams can prove true recovery against SLIs/SLOs and RTO/RPO rather than merely watching a health check turn green.
