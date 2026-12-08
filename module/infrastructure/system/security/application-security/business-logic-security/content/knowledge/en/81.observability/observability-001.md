# Business outcome metric

## 1. Technical outcomes do not tell the whole business outcome

In the **Observability** chapter, a business outcome metric is a measurement that describes a meaningful outcome for the business workflow: an order has been validly accepted, a refund has been confirmed, a request has been blocked for violating a rule, or a workflow remains stuck in an incomplete state.

An API returning `200 OK` may still have just accepted a tampered amount, bypassed approval, or operated on an object outside the caller's authorization. Conversely, `202 Accepted` may be the correct outcome for asynchronous refund intake, while the money has not yet been refunded. Looking only at response success rates, latency, and CPU usage will not distinguish these cases.

In business logic security, measurements need to help answer:

- How many valid business outcomes does the system produce, and how many workflows still have unknown outcomes?
- Are there any changes that violate business invariants, such as refunding more than the paid amount or executing without approval?
- Are object-level authorization probes, price tampering attempts, and duplicate submissions being blocked properly?
- Is a shift on a dashboard anomalous behavior or a collection error, retry, and asynchronous processing artifact?

**Metrics help detect and quantify issues; rule enforcement must still occur in the business processing path.** Do not use a "refund exceeded limit" alert to replace a limit check inside the transaction.

## 2. Defining outcomes from the state machine

### 2.1. Choose meaningful milestones

Consider an illustrative refund workflow:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REJECTED: Does not meet rules
    REQUESTED --> APPROVED: Meets approval conditions
    APPROVED --> SUBMISSION_PENDING: Reserve limit and create submission command
    SUBMISSION_PENDING --> PROCESSING: Interacting with payment gateway
    PROCESSING --> CONFIRMED: Refund outcome confirmed
    PROCESSING --> FAILED_FINAL: Failure verified
    REQUESTED --> CANCELLED: Cancelled per rules
    APPROVED --> CANCELLED: Cancelled before submission
    REJECTED --> [*]
    CONFIRMED --> [*]
    FAILED_FINAL --> [*]
    CANCELLED --> [*]
```

This is a hypothetical model to explain how to measure; a real product may need additional states. If a timeout leaves it unknown whether the payment gateway processed the request, the workflow stays in an appropriate verification-pending state rather than automatically transitioning to `FAILED_FINAL` and submitting a new refund.

Different milestones answer different questions:

| Milestone | What can be asserted | What cannot yet be asserted |
| --- | --- | --- |
| Request created | A new workflow object has been persisted | The request is valid or has been approved |
| Request approved | Approval conditions at that step were satisfied | The money has been refunded |
| Reserved and submission created | The system committed the internal processing step | The payment gateway confirmed the outcome |
| Refund confirmed | A refund outcome exists according to the system's confirmation criteria | The entire customer experience was good |
| Request rejected | A rejection decision was recorded | The system is definitely under attack |

A metric named `refund_success_total` is too ambiguous if the API team interprets it as "accepted" while the operations team interprets it as "refund confirmed." Name and describe it after a specific milestone, such as `business_refund_confirmed_total`.

### 2.2. Distinguish attempts from workflows

A user may click a button three times due to a lost connection, generating three API calls but only one refund request. A worker may also receive the same message multiple times. Those cases do not create additional business outcomes if the system handles idempotency properly.

Therefore, separate at least two units:

- **Command processing attempt:** used to observe traffic, retries, rejections, and conflicts.
- **Unique business object or transition:** used to count new workflows, terminal outcomes, and actual monetary value.

An idempotency key helps identify the same intent within the scope of the API contract. It does not replace the state machine: using a new key must still not make an already-submitted request eligible to be submitted again.

## 3. Write a metric contract before instrumenting

Each metric needs a definition concrete enough for two independent teams to count the same result.

| Contract item | Questions to answer |
| --- | --- |
| Business meaning | Is it measuring intake, reservation, confirmation, or rejection? |
| Observation unit | One request, one workflow, one state transition, or one violation finding? |
| Authoritative source | Committed data, ledger, reconciliation results, or API counters? |
| Counting point | After which commit, after which confirmation; event time or ingestion time? |
| Uniqueness rule | What prevents retries, replays, or job reruns from inflating the count? |
| Scope and unit | Which actions; count, seconds, or monetary amount per currency? |
| Analysis dimensions | Which bounded labels are necessary and allowed? |
| Unknown outcomes | How are pending workflows, timeouts, and late-arriving data handled? |
| Corrections | What happens when reconciling or correcting a previously published outcome? |
| Freshness and coverage | How do you know the pipeline is not stalled or missing sources? |

Example contract for `business_refund_confirmed_total`:

```text
Meaning: number of refunds reaching the verified CONFIRMED state for the first time.
Unit: one refund_id at a valid transition to CONFIRMED.
Source: durable event originating from a committed business change.
Uniqueness: producer + event type + refund_id + transition version.
Excluded: request intake, retries, replays, reservations, timeouts with unknown outcome.
Labels: channel from a bounded catalog; do not use refund_id as a label.
Corrections: separate correction events and reconciliation process.
Freshness: monitor backlog and time to apply events into the projection.
```

The word "success" must be accompanied by verifiable criteria. For refunds, confirmation criteria depend on the product's payment protocol; do not assume every successful network response is proof that money was refunded.

## 4. Choosing metric types and dimensions

### 4.1. An illustrative metric set

The names below are illustrative conventions, not mandatory names from any library.

| Metric | Type | Unit and meaning |
| --- | --- | --- |
| `business_command_attempts_total` | Counter | Number of command processing attempts by bounded disposition such as `accepted`, `replayed`, `rejected`, `error`, `unknown` |
| `business_refund_started_total` | Counter | Number of new committed refund workflow objects, counted once per object |
| `business_refund_terminal_outcomes_total` | Counter | Number of workflows reaching a terminal outcome for the first time, by `confirmed`, `rejected`, `failed_final`, `cancelled` |
| `business_refund_inflight` | Gauge | Number of workflows currently in each non-terminal state |
| `business_refund_duration_seconds` | Histogram | Distribution of duration from request creation to terminal outcome, segmented by outcome |
| `business_rule_rejections_total` | Counter | Number of blocked attempts by server-determined rule code |
| `business_invariant_violations_total` | Counter | Number of newly verified invariant violation state findings |
| `business_refund_confirmed_amount_minor_total` | Counter | Total confirmed refund amount, in smallest currency unit and separated by currency |
| `business_outbox_pending` | Gauge | Number of durable events waiting to be forwarded or applied, by defined stream |
| `business_event_projection_lag_seconds` | Gauge | Age of the oldest unapplied event in the stream |
| `business_telemetry_last_reconciled_timestamp_seconds` | Gauge | Timestamp of the stream's most recent successful reconciliation |

A counter represents a monotonically increasing cumulative value over a measurement lifecycle; rates and deltas over an interval are derived from observed samples. A gauge describes current state and can increase or decrease. A histogram retains the distribution of observations, not just an average.

`business_command_attempts_total` is an ingress measurement and may miss requests that fail before reaching the instrumentation point. It does not by itself become the authoritative source for a business ledger. Durable outcome metrics need to rely on events or records designed for that purpose.

If `business_refund_terminal_outcomes_total{outcome="confirmed"}` is already used, the number of confirmed refunds can be derived directly from that series. There is no requirement to create an extra independent `business_refund_confirmed_total` counter and risk the two counters diverging.

### 4.2. Keep labels bounded and server-sourced

Useful labels may include `action`, `outcome`, `channel`, `rule_code`, and `currency`, with controlled catalogs. Do not put `user_id`, `order_id`, `refund_id`, tokens, correlation IDs, email addresses, or free-text reasons into metric labels.

Every label combination creates a separate time series. For example, 4 actions × 5 outcomes × 3 channels already produces 60 combinations before multiplying by environment and other dimensions. Histograms also generate multiple series for buckets and cumulative sums. Adding labels with millions of values makes cost and queryability unmanageable.

IDs needed for investigation belong in access-controlled logs, traces, or audit records. If the system supports linking from a metric data point to a sample trace, that link also requires access control and does not replace complete audit data.

Outcome codes and rule codes must be selected by the server. Do not let clients send `outcome=confirmed`, self-assert a trusted `tenant_id`, or turn an arbitrary string into a label name. Error code catalogs should have a grouping value for invalid inputs to prevent creating new series per attacker-supplied string.

Tenant does not need to be added as a label on every metric. When analysis is required across a large number of tenants, use reports over an access-controlled data store, bounded bucketing, or another suitable query mechanism. Metric dashboards can also reveal transaction volume and business value, so access restrictions must be in place.

## 5. Outcome ratios require matching denominators and time windows

### 5.1. Do not divide two mismatched groups

Suppose in 10 minutes 20 new refund requests are created, while 90 older refunds are confirmed. Dividing `90 / 20 = 450%` is not a refund success rate. The numerator and denominator belong to different workflow cohorts.

There are two common perspectives, which must be named clearly:

- **Event-based within a window:** within 10 minutes, how many terminal outcomes of each type occurred? This describes current processing throughput and may include requests created earlier.
- **Cohort-based:** among requests created within the same time interval, how many reached each outcome by a cutoff time? This describes outcomes for the same input group.

For example, a cohort has 100 requests; after the observation period:

| State | Request count |
| --- | ---: |
| `CONFIRMED` | 70 |
| `REJECTED` | 10 |
| `FAILED_FINAL` | 5 |
| `CANCELLED` | 5 |
| Non-terminal | 10 |

The confirmed rate across the entire cohort is `70 / 100 = 70%`. The share of confirmed among finalized outcomes is `70 / 90 ≈ 77.8%`. If considering only the two terminal payment outcomes `CONFIRMED` and `FAILED_FINAL`, the ratio is `70 / 75 ≈ 93.3%`.

All three calculations can be useful, but they answer three different questions. Do not present the third number as the completion rate of the entire cohort because it excludes rejected, cancelled, and pending requests.

For every ratio, publish:

```text
Which states belong in the numerator and denominator?
Is the unit the same unique workflow?
What are the cohort selection window and cutoff time?
How are pending, late-arriving, cancelled, and indeterminate data handled?
If the denominator is 0, is "no data" displayed, or what convention applies?
```

Do not assign 100% success to an interval with no requests. Also display absolute counts alongside ratios: 1/1 and 10,000/10,000 are both 100% yet provide very different levels of evidence.

### 5.2. Valid rejections are not security failures

A drop in acceptance rate may mean the system is properly blocking a wave of price-tampering attempts. A rise in acceptance rate may also mean a release dropped an authorization or approval check. Therefore, do not optimize every metric toward "more successes is always better."

View valid outcomes, rejection reasons, invariant violations, attempt volume, and latency together. Determining whether a request is legitimate activity still requires context and investigation; do not infer it solely from an HTTP status or a client-sent label.

### 5.3. Late-arriving events and monetary data

A counter incremented when a projection applies an event typically reflects when the measurement system saw the event. It does not automatically move the event back into its historical business time window. If reporting by occurrence day is needed, use data with `occurred_at`, cutoff rules, and the ability to update reports when late events arrive.

Do not directly add VND and USD amounts, and do not divide refund amounts in a week by sales amounts of a mismatched order group and call that a cohort ratio. To compare values, align the object set, currency, unit, timestamp boundary, and adjustment handling.

Monetary metrics are observability signals. A ledger or reconciled business dataset is the basis for the product's financial accounting; a counter on a dashboard does not replace it.

## 6. Distinguish blocked attempts from violations that occurred

Two easily confused metrics are the number of rejections and the number of states violating an invariant.

| Signal | Example | Meaning |
| --- | --- | --- |
| Rule blocked an attempt | Missing approval, object authorization failure, idempotency key conflict | Unaccepted input occurred; context is needed to determine the cause |
| Invariant violated in committed data | Total refunded and reserved exceeds refundable amount; executed without valid approval at execution time | Indicates control failure or corrupted data; requires verification and remediation |
| Anomalous workflow signal | Many amounts just below approval threshold, high retries, growing backlog | An investigation signal; does not by itself prove a violation |

Some invariants that can be monitored in the example:

```text
refunded_amount + reserved_refund_amount <= refundable_amount
each refund_request has at most one active submission step
actions requiring approval have an approval decision with the matching scope
requester and approver are distinct when policy requires separation of duties
every confirmed outcome links to a valid command and object
```

Historical approval checks must use the data and policy effective at execution time. An approval revoked today does not automatically prove yesterday's transaction was wrong if it was valid then and policy allowed it. Similarly, checking order prices must compare against the pricing decision and promotions applied at checkout, not mechanically compare against current catalog prices.

If a scan job sees the same invalid state every minute, do not increment a "new violations" counter every minute. Store a finding with a stable key per invariant and object/version or a violation-episode identification rule; increment the counter only on new findings. Open findings can be a separate gauge. Object IDs live in an access-controlled findings store, not in metric labels.

A verification check independent of the processing branch itself can uncover instrumentation blind spots. If an endpoint skips the authorization check and also skips the code that records rejection metrics, zero rejections do not indicate the system is safe.

## 7. Collecting from committed changes and deduplicating

### 7.1. Trustworthy boundary

For critical outcomes, one design is to persist the business change and the outbox in the same transaction. A consumer reads the durable events and updates a projection for metrics.

```mermaid
flowchart LR
    A[Business command] --> B[Check authorization, invariants, and state machine]
    B --> C[Transaction: changes and outbox]
    C --> D[Committed event]
    D --> E[Deduplicating projection]
    E --> F[Exporter and metric store]
    G[Business data and independent reconciliation] --> H[Check missing, duplicate, and wrong outcomes]
    H --> E
```

The diagram shows the path for counting committed outcomes. API attempt metrics are a separate observation path and must not be arbitrarily added to business outcome counts.

If a counter is incremented before commit, a transaction rollback can still leave behind a false "success." If a counter is only incremented in memory after commit, the process can crash in between and lose that increment. An outbox durably persists the intent to emit an event alongside the change; subsequent delivery and application still require retries, deduplication, and monitoring.

An input event for the projection can have the following structure:

```json
{
  "event_id": "evt-rfd-42-v7",
  "schema_version": 1,
  "producer": "refund-service",
  "event_type": "REFUND_TERMINAL",
  "refund_id": "RFD-42",
  "aggregate_version": 7,
  "tenant_id": "tenant-08",
  "previous_state": "PROCESSING",
  "new_state": "CONFIRMED",
  "outcome": "confirmed",
  "process_started_at": "2026-11-22T03:00:00Z",
  "occurred_at": "2026-11-22T03:15:00Z",
  "amount_minor": 450000,
  "currency": "VND",
  "channel": "support",
  "decision_ref": "decision-63"
}
```

`refund_id` and `tenant_id` enable verification, deduplication, and investigation within the event payload, but that does not mean exporting them as metric labels. Event sources must be authenticated and authorized to publish. A JSON payload with a matching `producer` field does not automatically make an event trustworthy.

Timestamps used to compute business durations must have consistent sources and conventions. Do not rely on client-reported timestamps as the sole basis. Clock skew or invalid timestamps must be detected rather than silently clamping negative durations to 0 to hide the issue.

### 7.2. Illustrative projection in Java pseudocode

In the example, a refund object has only one terminal outcome within the defined lifecycle. If a product allows reopening a workflow, a separate lifecycle and adjustment model is required rather than treating every entry into a terminal state as a new refund.

```java
ApplyResult applyTerminalOutcome(RefundTerminalEvent event) {
    validateSourceAndSchema(event);
    TerminalFact fact = terminalMapper.toVerifiedFact(event);

    return projectionTx.required(() -> {
        if (appliedEvents.containsSamePayloadOrThrow(event)) {
            return ApplyResult.DUPLICATE;
        }

        boolean newFact = terminalFacts.insertIfAbsent(fact.refundId(), fact);
        if (!newFact) {
            // The same outcome may be replayed with a different envelope.
            // Conflicting content must be quarantined for investigation.
            terminalFacts.requireSameBusinessFact(fact);
            appliedEvents.record(event);
            return ApplyResult.DUPLICATE;
        }

        durableCounters.incrementTerminalOutcome(fact.outcome(), fact.channel());
        durableHistograms.observeDuration(
            fact.outcome(), fact.durationSeconds()
        );

        if (fact.outcome() == Outcome.CONFIRMED) {
            durableCounters.addConfirmedAmount(
                fact.currency(), fact.amountMinor()
            );
        }

        appliedEvents.record(event);
        return ApplyResult.APPLIED;
    });
}
```

This is pseudocode describing design, not a standalone runnable example. Key conditions include:

- Database uniqueness constraints exist for applied events and terminal outcome facts, even under concurrent consumer processing. Do not use unprotected check-then-insert operations.
- If the same `event_id` has a different payload, a conflict must be detected rather than ignored. If the same workflow has two conflicting terminal outcomes, do not overwrite the old outcome or add another success; route it to a conflict-handling and reconciliation flow.
- Facts, processed markers, cumulative totals, and durable histogram buckets update together inside the projection transaction. `durableCounters` here refers to cumulative state stored in the projection store, not an external counter increment call expected to roll back with the database.
- The exporter reads committed data. There is no atomic "mark done and send increment over the network" step if the two systems lack corresponding guarantees.
- The mapper validates that outcome belongs to the catalog, state is valid, and currency, amount, and required timestamps are valid. Relying solely on a `confirmed` label in the message is insufficient.
- Invalid or conflicting events must be quarantined and alerted per policy; do not let an infinite retry on a bad message stall the entire stream unnoticed.

This mechanism protects fact application within the scope of the designed transaction. It does not automatically guarantee "exactly once" for all side effects across multiple systems.

### 7.3. Restarts, sharding, and rebuilding projections

If counters are exported from memory, process restarts and resets must be handled. If exporting totals from a durable store, avoid double-counting the same total across multiple replicas scraped as independent sources. When sharded, each shard must represent a non-overlapping partition of the data before aggregation.

Replaying history to rebuild a projection must not re-increment the serving system's live counters. Build a separate new projection, reconcile it, and switch sources in a controlled manner. Deduplication marker retention must match replay capabilities; purging markers too early and then re-reading history will cause overcounting.

Histograms must have buckets suited to workflow durations, which may range from seconds to hours depending on the product. Do not average per-instance p95 values to derive a system-wide p95; aggregate distributions according to the histogram mechanism in use.

## 8. Monitoring the accuracy and freshness of telemetry itself

A dashboard can look completely peaceful simply because a consumer has stopped. Zero violations is only meaningful when you know data is still being collected and checked with appropriate coverage.

Monitor at least:

- Number of pending events and age of the oldest unapplied event.
- Timestamp of the most recent successful projection apply or reconciliation.
- Number of malformed messages, schema conflicts, quarantined messages, and retries.
- Scope of data scanned versus scope required to scan in invariant checks.
- Discrepancies between authoritative business data and applied facts, at the same cutoff point.

Zero lag when there are no pending events is only trustworthy if the collector is running and has checked the source. Missing metric samples or a disconnected exporter does not mean zero backlog.

Reconciliation must align on a watermark or timestamp boundary. If a business outcome just committed but the event has not yet reached the projection, a temporary discrepancy is not necessarily data loss. Compare only the slices eligible to appear on both sides, while tracking the portion that has not caught up.

For actions requiring mandatory audit, business changes and minimum audit data must still uphold the business path's guarantees. A temporarily degraded remote analytics metric store does not necessarily have to block all operations; events can be held durably for later forwarding. Whether to continue or restrict an action must follow operational policy and designed guarantees, not whether a dashboard can currently render.

## 9. Dashboards and alerts tied to operational decisions

### 9.1. What should a dashboard show?

| Observation group | Content to place side by side | Question to answer |
| --- | --- | --- |
| Terminal outcomes | Counts of `confirmed`, `rejected`, `failed_final`, `cancelled` and ingress volume | At which step of the workflow did the change occur? |
| Incomplete workflows | Inflight counts by state and age of waiting items | Is there a bottleneck or forgotten indeterminate outcomes? |
| Business controls | Rejections by rule code and verified invariant findings | Are controls blocking bad inputs or letting invalid states through? |
| Repeated execution | `replayed` attempts, key conflicts, event replays | Is rising traffic actually creating more transactions? |
| Business value | Confirmed monetary totals by currency and reconciliation data | Is the impact larger than transaction counts suggest? |
| Telemetry quality | Lag, backlog, projection errors, last reconciliation | Can we trust the freshness and completeness of the panels above? |

Durations of completed workflows easily miss the longest-stuck workflows because those have not yet recorded an observation into the histogram. Therefore, place the duration distribution alongside the age of inflight items. A prettier p95 while stuck requests increase is not necessarily an improvement.

If presenting a funnel, state clearly whether it is a funnel of the same cohort or event counts at each step within a window. Independent windowed bars do not strictly have to decrease monotonically because they can come from different cohorts.

### 9.2. Alert on meaning, not just a percentage

Examples of alert conditions:

| Condition | Initial interpretation | Investigation direction |
| --- | --- | --- |
| New finding of refund exceeding balance or missing approval at execution | Critical rule may have been broken | Verify facts, blast radius, and committed actions |
| Authorization rejections rising alongside attempt traffic | Possible abuse, misintegration, or permission change | Break down by action, bounded error code, and release context |
| Many amounts just below approval threshold in related group | Possible structuring to evade controls | Investigate in access-controlled detailed data, check aggregate rules |
| Inflight and waiting age rising while terminal outcomes drop | Possible processing or partner outage | Check outbox, workers, unknown states, and reconciliation |
| Outcome count drops while projection lag rises | Measurement pipeline may be slow; insufficient basis to say business volume dropped | Check pipeline before concluding a trend |
| Monetary value spikes without corresponding count increase | Possible large transactions or price/amount tampering | Check pricing data and point-in-time approvals |

An illustrative threshold such as "rejections exceed 20% in 5 minutes with at least 100 attempts" must be calibrated to the product. Numerator and denominator must share the same action, scope, and window. If each attempt can produce multiple failed rule codes, the sum of failed codes is not the number of rejected attempts; the ratio could exceed 100%. Use attempt disposition or a single primary cause code for the ratio, while keeping all failed-rule statistics in a separate metric.

With low volume, prioritize absolute counts and appropriate windows. For serious verified invariant violations, even a single case may warrant action rather than waiting for enough volume to clear a statistical threshold. Threshold values here illustrate the reasoning, not a universal configuration for all systems.

Do not automatically halt all refunds simply because the rejection rate rises. If a mechanism exists to throttle or pause an action, predefine its conditions, scope, owner, recovery procedure, and impact on in-progress requests.

### 9.3. From alert to evidence

An alert-handling flow can include:

1. Check exporter, projection lag, scan coverage, and reconciliation watermark to establish measurement trustworthiness.
2. Identify action, outcome, time range, and affected scope using controlled dimensions.
3. Query access-controlled logs, traces, or audits to find specific objects and decisions; do not expand metric labels to hold every ID.
4. Cross-check states, versions, pricing decisions, approvals, and real side effects. For refunds, distinguish reservations from partner confirmations.
5. Determine whether it is a measurement bug, business logic bug, dependency outage, or abuse indicator. One alert can stem from multiple combined causes.
6. Take action per authorized operational runbooks, preserve investigation trails, and reconcile after remediation.

## 10. Numerical example with retries and event replays

Suppose request `RFD-42` was created exactly once, has been approved, and has an amount of 450,000 VND. Consider only calls to the `REFUND_SUBMIT` action:

1. The first submission reserves successfully and returns an accepted status.
2. The client does not receive the response and resends with the same key twice; the system returns the stored result.
3. A worker processes and confirms the refund. The confirmation event is delivered to the consumer twice with the same identity.
4. Another call uses a new key to resubmit the already-finished request; the state machine rejects it.

Once the pipeline has caught up, the desired measurements are:

| Measurement | Value or increment |
| --- | ---: |
| Submit attempts with disposition `accepted` | 1 |
| Submit attempts with disposition `replayed` | 2 |
| Submit attempts with disposition `rejected` | 1 |
| New refund workflows started | 1 |
| Terminal outcome `confirmed` | 1 |
| Confirmed amount total in VND | 450,000 |
| Duration observations for this workflow | 1 |
| This workflow still inflight | 0 |

The workflow-started counter comes from the request creation step, not from the four submit calls. Two event deliveries also do not produce two confirmations. If the confirmed amount increases to 900,000 merely because the consumer redelivered a message, that is a measurement pipeline bug, not automatic proof that the customer was refunded twice. Reconcile against the ledger or payment outcomes to establish actual side effects.

Conversely, accurate metrics do not rescue a broken business implementation. If two new keys genuinely create two unauthorized refunds, fix the state machine, concurrency control, and idempotency on the processing path; do not merely tweak the dashboard to filter out events.

## 11. Testing metrics in logic attack scenarios

Tests should verify actual state, durable events, metric increments, and investigative data simultaneously. The rows below are test design suggestions for applications.

| Scenario | Business outcome to preserve | What to verify in metrics |
| --- | --- | --- |
| Tamper price on client and call API | Server prices or rejects per rules; never accepts arbitrary price | No valid success recorded from client price; rejection signal emitted if blocked |
| Submit object belonging to another tenant or user | No unauthorized modification | Authorization failure signal uses bounded code; no IDs or sensitive data leaked in labels |
| Bypass approval or use out-of-scope approval | Do not execute approval-required action | Rejections and terminal outcomes are distinct; confirmed count does not increment |
| Resend with same key after lost response | Only one business change occurs | Replay attempts may increment, outcomes and monetary value do not increment again |
| Resubmit same object with a new key | State machine still prevents duplicate execution | No second terminal outcome just because the key changed |
| Two concurrent commands contend for same limit | Total reserved and refunded does not exceed invariant | Accepted count matches committed changes, losing transaction is not counted as success |
| Transaction rolls back after preparing event | No committed change and no corresponding outbox | No success outcome recorded from rolled-back transaction |
| Consumer crashes after updating projection but before ack | On redelivery, fact is not re-applied | Counters, monetary totals, and histograms do not increment a second time |
| Same event ID with altered payload | Do not trust or overwrite conflicting content | Quarantined/alerted path triggered, new numbers not silently added |
| One refund has two conflicting terminal events | Held for reconciliation, not treated as two workflows | Conflict detected and active fact kept clear |
| Projection stops while API keeps running | Business operates per designed guarantees; events stay durable | Dashboard shows lag, stale data, or missing data instead of claiming 0 violations |
| Flood of arbitrary reasons or IDs from client | Does not affect label catalog | Series count does not grow per caller-supplied string |
| Late-arriving or out-of-order events | Outcomes and versions handled per contract | Event-time reports and current ingestion counts are not conflated |
| Scan job repeatedly sees same invalid state | One open finding, not thousands of new incidents | New-findings counter does not increment on every scan of the same error |
| Rebuild projection from history | Does not alter business side effects | Live serving counters are not mixed with historical backfill |

Concurrency tests must create real contention at the check/update boundary rather than merely sending two sequential requests. Consumer tests must simulate crashes right between commit and delivery acknowledgment. Label tests must send diverse input values to uncover unbounded cardinality paths.

Do not use API response counts as the sole oracle. After testing, cross-check authoritative data and wait for projections to catch up under deterministic conditions rather than sleeping an arbitrary duration and treating metric numbers as the final verdict.

## 12. Limitations to understand when interpreting results

**Counters are not historical tables you can edit arbitrarily.** If a previously published outcome is found to be wrong, do not simply decrement a counter by one or subtract an amount from a counter meant to increase monotonically. Use correction events, reconciliation data, and an appropriate net-value reporting method. Originals, adjustments, and reasons must be traceable; raw confirmed totals and net adjusted values are two different quantities.

**Counts do not fully reflect damage.** One large transaction can matter more than many small ones. Therefore, look at counts, values, and object scope together while preserving currency separation and data access controls.

**Certain aggregations can hide failing segments.** A system-wide rate may appear stable while a specific channel or deployment version drops sharply. Add only genuinely useful, bounded dimensions; for finer-grained analysis, switch to an appropriate data source rather than opening unbounded labels.

**Not all data is sampled equally.** Sampled traces can help find examples to investigate, but they do not automatically represent exact transaction totals. If a complete-outcome metric is needed, the computation source must have matching coverage; do not count sampled traces and call that a business total without clear estimation methods and bounds.

**Seeing no alerts does not prove there is no abuse.** There may be instrumentation blind spots, unchecked rules, or behavior technically within permissions that violates business intent. Metrics must be combined with invariant design, audits, testing, and context-aware investigation.

## 13. Design principles to uphold

For business outcome metrics to be useful for business logic security, maintain the chain from **rules and state machines**, through **committed changes**, to **verifiable events** and **measurements with clear contracts**.

1. Name metrics after actual business milestones; separate intake, approval, reservation, and outcome confirmation.
2. Separate request attempts from unique workflows and transitions. Retries do not create additional successes.
3. Distinguish blocked rules from broken invariants; each signal leads to a different response.
4. Ratios must share the same unit, scope, cohort, or time window; display pending counts and absolute numbers.
5. Count from authoritative sources, deduplicate using durable data, and reconcile the measurement pipeline against business state.
6. Keep labels bounded, do not trust client-asserted outcomes, and do not place sensitive data in metrics.
7. Monitor telemetry freshness, coverage, and errors before using a dashboard to conclude the system is safe.
