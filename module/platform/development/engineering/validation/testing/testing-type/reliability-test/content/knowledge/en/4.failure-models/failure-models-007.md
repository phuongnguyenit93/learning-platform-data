# Distinguishing Detected Failures from Silent Failures

A service can stop responding and immediately trigger alerts, yet it can also keep returning HTTP 200 while dropping part of the data, returning stale results, or recording an incorrect business state. The second case is dangerous because the system looks healthy: requests succeed, logs show no exceptions, and availability dashboards stay unchanged while users already receive wrong outcomes.

In reliability testing, **detected failures** and **silent failures** must be distinguished to evaluate both operational observability and service correctness. The `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module covers SLIs/SLOs, soak testing, fault injection, failover, dependency failures, overload, data consistency, and recovery evidence against RTO/RPO. This lesson focuses on recognizing signals, finding detection gaps, and designing tests that prove the system does not mask discrepancies.

## 1. Detected failures vs. silent failures

A **detected failure** is a failure that produces signals recognizable by observability systems or operational workflows. Examples: requests returning 5xx, timeouts exceeding thresholds, stopped processes, abnormal queue growth, or failed health checks. Signals may be logs, metrics, traces, platform events, or user-reported alerts.

A **silent failure** is a failure that occurs without being timely recognized by existing detection mechanisms. The service may still respond and aggregate metrics may look normal. Examples:

- An API returns 200 while some records are omitted from the result.
- A consumer acknowledges a message as processed even though changes were not durably saved.
- A replica or cache returns stale data without a freshness indicator.
- A unit conversion or field mapping is wrong yet still generates a valid payload.
- An event is lost between two systems without exceptions or sequence-gap alerts.
- A report completes successfully while skipping a tenant group or data partition.

The difference lies in detectability, not merely severity. A silent failure can cause greater damage than a visible failure because it persists and propagates into dependent systems. Conversely, an early-detected failure can be isolated before creating major impact.

| Aspect | Detected failure | Silent failure |
|---|---|---|
| Manifestation | Clear abnormal signals such as timeouts, 5xx, process down | May return protocol-valid responses that are wrong in content or business logic |
| Observability | Logs, metrics, traces, or health checks usually show anomalies | Existing signals may not change or lack sensitivity |
| Detection | Alerts or operators notice within a defined timeframe | May be discovered only via reconciliation, complaints, or independent checks |
| Risk | Visible service outage or degradation | Discrepancies accumulate, propagate, and have hard-to-pinpoint start times |
| Required evidence | Detection timestamp, scope, outage and recovery durations | Invariants, source-of-truth reconciliation, sequences, checksums, freshness, and audit trails |

Not every anomaly without an alert is a silent failure. There may be no failure yet, or measurements were not designed to observe that behavior. Therefore, define the correct service contract before concluding a result is wrong.

## 2. Why failures may produce no signals

A failure can remain silent when observability signals reflect only technical uptime while the service contract covers business outcomes and data. An endpoint returning 200 proves the HTTP layer answered; it does not prove the order was created accurately, data is complete, or changes survived failover.

Common gaps include:

- **Measuring liveness only:** the process is alive yet fails to complete work properly. Liveness does not replace readiness or end-to-end journey checks.
- **Measuring status codes only:** responses succeed while results are wrong, incomplete, or stale.
- **Not checking completeness:** the system counts requests yet misses events or records lost in transit.
- **Not checking consistency:** individual components appear healthy yet data between them mismatches.
- **Lacking independent verification:** the very component producing data self-reports it as valid, with no external source verifying.
- **Over-aggressive sampling or aggregation:** rare signals or errors concentrated on one tenant or partition get buried in aggregate numbers.
- **Monitoring failing alongside the system:** metrics, logging, or alerting pipelines stop collecting so dashboards stop updating, while stale panels still look normal.
- **Misaligned alert thresholds:** alerts trigger only on error rate or latency thresholds while wrong data goes unmeasured.

A key area to inspect is **monitoring blind spots**: regions of behavior unobserved by monitoring systems. For instance, collecting metrics solely at the gateway lets the team see completed requests without knowing whether downstream consumers succeeded in persisting data.

## 3. Tracing from fault to undetected impact

Silent failures still have causes, erroneous states, and impacts. The difference is that the detection step is missing or arrives late.

```mermaid
flowchart TD
    F[Fault: code, config, network, or data bug] --> E[Error: erroneous internal state]
    E --> S[Failure: service contract violated]
    S --> U[User or data impact]
    S --> D{Suitable detector exists?}
    D -->|Yes| A[Metrics, logs, traces, or reconciliation detect]
    A --> R[Alert, isolation, and remediation]
    D -->|No| H[Silent failure persists]
    H --> L[Late discovery via reconciliation or reports]
    L --> R
```

Example: a consumer receives an `OrderPaid` event, updates order status in memory, and ACKs the message before the transaction commits. The process crashes right after ACK. The broker does not redeliver because the message was acknowledged; the consumer still passes health checks when restarted. Without reconciliation between the payment ledger and order states, the system can leave the order unpaid for a long time.

When analyzing such scenarios, identify the initial fault, first erroneous state, where the failure broke the contract, which detector can recognize it, and the duration from occurrence to detection. This duration is **detection latency**. For silent failures, detection latency can be far longer than incident resolution time once the root cause is known.

## 4. Designing multi-layered detection

No single detector fits every failure type. Combine independent observation layers to catch process health, request behavior, and data correctness.

| Detection layer | What it checks | Signal examples |
|---|---|---|
| Infrastructure and process | Are nodes, processes, disks, networks, and resources operating? | CPU, memory, disk usage, process health, node heartbeats |
| Service and dependency | Are components receiving and processing requests within bounds? | Availability, error rate, timeouts, connection pools, dependency latency |
| User journey | Can users complete end-to-end operations? | Synthetic transactions, checkout completion rate, p95/p99 |
| Data correctness | Do results satisfy invariants and business rules? | Reconciliation, checksums, counts, sums, uniqueness, and state transitions |
| Event stream completeness | Are any events lost, duplicated, or stuck? | Sequence gaps, consumer lag, dead-letter queues, watermarks |
| Freshness and convergence | Is data updated within limits? | Replication lag, data age, read-after-write times |
| Monitoring pipeline | Is the observability system itself still collecting and alerting? | Collector heartbeats, last metric timestamp, alert delivery tests |

Layers must complement one another. Health checks tell whether a service can accept traffic; synthetic transactions test a representative journey; data reconciliation verifies results after components finish processing. A reliable system needs both fast signals for immediate response and deep checks to catch subtle discrepancies.

### Choosing detectors by data type

- **Counts and aggregates:** compare record counts, monetary totals, or event counts between source and target within matching scopes and windows. Comparing counts alone can miss one missing record offset by one duplicate; pair with unique keys.
- **Checksums or hashes:** detect unintended content changes when both sides must hold identical data. Normalize ordering, encoding, and hashed fields to avoid false mismatches.
- **Sequence numbers and watermarks:** detect gaps or delays in event streams. Sequences need clear scope per partition or producer; do not infer lost events solely from non-contiguous numbers if the system permits gaps.
- **Business invariants:** check relationships that must always hold, such as line-item sums matching order totals, one idempotency key creating one transaction, or order status aligning with payment status.
- **Freshness checks:** measure data age and last update timestamps; define distinct thresholds per data type.
- **Independent cross-checks:** use an authoritative source or separate audit stream for comparison. If both data source and detector share the same buggy logic, the check can repeat the same discrepancy.

Reconciliation does not have to run synchronously on every request. It can run in batches or background jobs if detection latency permits. For financial data or sensitive operations, define reconciliation windows and discrepancy handling aligned with risk.

## 5. Distinguishing detection failures, alerting, and remediation

Detecting a failure is the first step; a signal holds operational value only when translated into appropriate action. Distinguish:

1. **Signal:** metric, log, trace, event, or reconciliation result indicating an anomaly.
2. **Detection rule:** condition combining signals, time windows, and thresholds to conclude a problem exists.
3. **Alert:** notification routed to the responsible person or system with severity and context.
4. **Response:** isolation, load shedding, failover, rollback, recovery, or opening an investigation workflow.
5. **Verification:** confirming impact stopped, data is repaired or reconciled, and SLIs/SLOs recovered.

A detector can yield false positives (reporting errors while the system meets its contract) or false negatives (missing failures). Overly sensitive thresholds cause alert fatigue and unnecessary failovers; overly loose thresholds prolong incidents. Evaluate detector accuracy using test scenarios with known outcomes.

For silent failures, do not measure only from alert to incident closure. Record separately when the failure started, when the detector caught it, when owners noticed, when impact was isolated, and when data was restored. That separates detection latency from response and recovery times.

## 6. Turning silent failures into test scenarios

Scenarios must simulate a contract breach that conventional signals may miss, then prove an independent detector catches it. Follow this sequence:

1. **Select journey and contract:** define valid inputs, expected outputs, invariants, authoritative data sources, freshness limits, and SLOs.
2. **Identify injection points:** choose places to safely introduce discrepancies in test environments, such as dropping an event, delaying a replica, serving stale cache, stripping a payload field, or interrupting writes after ACK.
3. **State hypothesis:** describe which signals are expected to stay normal, which detector must fire, within what time, and what details alerts must contain.
4. **Record baseline:** save metrics, logs, traces, sequences, checksums, counts, and business results before injecting faults.
5. **Inject fault controllably:** alter only one primary variable in initial runs; limit tenants, partitions, data volume, and duration.
6. **Verify detection:** confirm the detector identifies the discrepancy type, alerts route properly, and events trace back to affected requests/events.
7. **Recover and reconcile:** repair or replay data per policy, verify no duplicates are created, and confirm invariants and SLIs/SLOs returned to target.

Example scenarios:

| Injected fault | Surface signals that may stay normal | Detectors to verify |
|---|---|---|
| Drop an event in a partition | Ingest API and other consumers stay healthy | Sequence gaps, count reconciliation, consumer watermarks |
| Return stale cache | HTTP 200 and low latency | Data age, version, or freshness SLI |
| ACK message before commit | Low broker lag, normal consumer heartbeat | Reconciliation of events against durable persisted state |
| Strip a payload field | JSON still parses cleanly | Business schema, completeness, and invariants |
| Write with wrong tenant key | Request succeeds, structurally valid data | Tenant isolation tests and access-scope reconciliation |
| Stop collector from sending metrics | Dashboard retains last known figures | Collector heartbeats and stale-metric alerts |

## 7. Practical example: payment event lost after ACK

Suppose the payment service emits a `PaymentConfirmed` event to the order service. The order service receives the event, updates order status, and ACKs the broker. A bug in processing order sends the ACK before the durable write transaction commits. If the process crashes at that exact moment, the broker will not redeliver while the order status remains un-updated.

If dashboards track only process health, consumer lag, and HTTP 2xx rates, every metric can appear normal. Detection requires reconciliation between confirmed payment transactions and order states using payment ID or correlation ID as the join key. Sequence/watermark checks can also detect missing events in a partition.

Test scenario:

1. Create a batch of test orders and save the list of confirmed payment IDs from the authoritative source.
2. Inject a fault stopping the process after ACK but before committing order state. Restrict the test to a test tenant or partition.
3. Verify health checks and consumer lag may remain green; the reconciliation detector must catch confirmed payments lacking order state transitions within the specified window.
4. Inspect alerts to confirm they include join IDs, timestamps, partitions, and mismatch counts needed for investigation.
5. Run recovery or safe event replay procedures. Verify idempotency prevents duplicate updates and final order states match payments.
6. Measure detection latency, discrepancy resolution time, recovered record counts, and confirm zero lost or duplicate transactions.

Pass criteria require more than just an alert firing. Detection must occur within defined time bounds, alerts must carry actionable details, recovery must restore accurate data, and relevant SLIs must return to target.

## 8. Incorporating detectability into SLIs/SLOs and reliability evidence

SLIs/SLOs should not cover only availability and latency. For data-heavy or asynchronous journeys, include metrics for correctness, completeness, freshness, and discrepancy detection time.

| Metric | Definition to clarify | Testing significance |
|---|---|---|
| Detection latency | Time from failure start until detector records it | Verifies silent errors are caught early enough |
| Reconciliation mismatch rate | Ratio or count of mismatched records per key and window | Detects missing, duplicate, or wrong states |
| Data freshness | Data age or update delay | Detects stale caches/replicas |
| Event completeness | Expected vs. processed events per partition | Detects lost or stuck events |
| Invariant violation count | Number of business rule violations | Measures failures response codes cannot show |
| Monitoring pipeline health | Last metric/log arrival time and collector heartbeats | Detects when the detector itself loses visibility |

These metrics require clear windows, scopes, reconciliation keys, and exclusion policies. Do not lump all data discrepancies into one ratio if severities differ. A single tenant-isolation breach or lost confirmed transaction can be a fail condition even when overall mismatch percentages are tiny.

When testing failover and recovery, verify both business systems and observability pipelines. RTO runs until critical journeys return to SLO; RPO is verified by the last consistent data point and confirmed writes. If metrics stop updating during failover, an empty or unchanged dashboard cannot count as evidence of service health.

## 9. Detector specification and test criteria template

The template below helps specify a detector for silent discrepancies. Replace placeholder values with thresholds agreed upon by service owners.

```yaml
silent_failure_check:
  journey: payment-to-order
  invariant:
    - every_confirmed_payment_has_matching_order_state
    - one_payment_id_maps_to_one_order_transition
  source_of_truth: payment-ledger
  comparison:
    join_key: payment_id
    expected_state: confirmed
    observed_state: order_status
  detection:
    method: scheduled_reconciliation
    interval: approved_interval
    max_detection_latency: approved_target
  alert:
    include:
      - payment_id
      - order_id
      - partition
      - first_seen_at
  recovery:
    method: idempotent_event_replay
    rto: approved_target
    rpo: approved_target
  evidence:
    - reconciliation_report
    - event_trace
    - durable_order_state
```

| Criterion | Pass when | Fail when |
|---|---|---|
| Detection | Discrepancy is caught within detection latency bound | Discrepancy persists too long or goes unrecognized |
| Localization | Traceable to ID, partition, timestamp, and component | Generic alert lacking investigative data |
| Accuracy | Detector separates real discrepancies from allowed eventual states | Frequent false alarms or missed test cases |
| Recovery | Data is safely repaired/replayed and invariants restored | Duplicates created, more data lost, or state stays wrong |
| Observability | Metric/alert pipeline has heartbeats and detects its own outage | Dashboard holds stale values without alerting |

## 10. Common mistakes when evaluating silent failures

- **Treating HTTP 200 as complete proof of success.** Must check business results, data, and invariants.
- **Relying only on exception logs.** Silent failures often raise no exceptions; independent checks and reconciliation are needed.
- **Letting components self-certify their own results.** Detectors need independent sources or cross-checks where risk demands.
- **Not testing monitoring pipelines.** Dropped metrics or alerts can make systems look healthy via stale dashboard displays.
- **Measuring only alert response time.** Measure from failure start to detection first, then handling and recovery times.
- **Not verifying after remediation.** Closing an alert does not prove data is correct or SLIs/SLOs returned.
- **Reconciling without explicit keys or scopes.** Aggregate counts can hide one missing and one duplicate record; unique keys, partitions, and time windows are required.

Both detected and silent failures belong in a failure model. Reliability testing must prove the system detects both outages that halt responses and discrepancies that continue returning seemingly valid responses. Combining health checks, SLIs/SLOs, synthetic transactions, invariants, sequences, freshness checks, and independent reconciliation shortens detection time, contains discrepancy spread, and proves recovery with data evidence.
