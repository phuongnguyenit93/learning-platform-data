# Defining Measurement Windows, Denominators, and Exclusions

An SLI is meaningful only when the team can accurately answer three questions: over what time interval is data collected, which events enter the calculation, and which cases may be excluded from measurement. These three decisions directly affect SLO outcomes. The same log set can yield different percentages if time windows, request counting, or exclusion rules differ.

In reliability testing, define these rules before running tests or concluding a system meets objectives. Apply them consistently across normal load, fault injection, failover, and recovery phases. Changing denominators after seeing results can unintentionally mask dependency errors, timeouts, or data loss during recovery.

This lesson focuses on designing measurement windows, defining units and denominators, handling late or duplicate events, and building an exclusion list backed by verifiable rationale. The goal is producing measurements that are reproducible, explainable, and reconcilable with business data.

## 1. Structure of an SLI Measurement

For a ratio-based SLI, the basic formula is:

\[
\text{SLI} =
\frac{\text{good events in measurement scope}}
{\text{total eligible events in measurement scope}}
\times 100\%
\]

In this formula:

- **Good events** are events satisfying published quality criteria.
- **Denominator** is the complete set of eligible events for evaluation, including both good and bad events.
- **Measurement scope** specifies the capability, users, environment, timing, and traffic types included.
- **Measurement window** specifies the time span over which events are aggregated to evaluate the SLO.

For example, an API processes 10,000 valid requests in a 1-hour window. 9,980 return accurate results within the time threshold. The SLI is:

\[
\frac{9,980}{10,000}\times 100\%=99.8\%
\]

The remaining 20 requests still belong in the denominator if they were eligible requests that timed out, returned server errors, returned wrong results, or exceeded the defined latency threshold. Never remove them from the denominator simply because the cause was a database or external service; if users called your service and did not get the promised outcome, their experience was still impacted.

Before writing metric queries or dashboards, explicitly state whether the measurement unit is a request, transaction, event, user session, or time interval. These units are not interchangeable. One transaction can spawn multiple requests; one request can be retried multiple times; one event can be delivered multiple times yet create only one business side effect.

## 2. Choosing an Appropriate Measurement Window

A measurement window is the time period used to aggregate events and assess an SLO. Two types are common:

| Window Type | How It Works | Best Suited For |
|---|---|---|
| Fixed calendar window | Starts and ends on calendar boundaries, e.g., day, week, or month | Periodic reporting, monthly SLA reconciliation, executive reporting |
| Rolling window | Always calculated over the most recent span, e.g., trailing 7 or 30 days from current time | Continuous tracking of recent health, SLO alerting, ongoing operational decisions |

### 2.1. Fixed Calendar Window

For example, an SLO is evaluated from 00:00 on the first day of the month to 23:59:59 on the last day of the month in a specified time zone. Results map directly to monthly reports and SLA clauses.

The advantage is intuitive reporting boundaries that are easy to archive and compare across periods. However, an outage starting right before midnight on the last day of the month and ending after midnight on the first day splits across two windows. Months also vary in day count, so time-based error budgets must match each period’s actual length.

### 2.2. Rolling Window

For example, at 15:00 today, a 30-day rolling SLO aggregates data from 15:00 thirty days ago until 15:00 today. One hour later, the window boundaries shift forward by one hour.

Rolling windows continuously reflect recent service quality and avoid splitting outages across month boundaries. However, results can shift as old data ages out of the window even without new events. Dashboards should clearly show the window’s actual start and end timestamps.

### 2.3. Choosing Window Length

Short windows react quickly to incidents yet fluctuate easily under low traffic. Long windows are steadier and suit long-term targets, though they can dilute a newly emerging degradation.

Multiple windows can serve different purposes:

- Short windows to detect incidents and trigger alerts.
- Medium windows to track trends and error budget burn rates.
- Long windows to evaluate committed-period SLO compliance.

Do not change a published SLO window merely because one test run gave unfavorable results. If a change is necessary, document the rationale, effective date, comparability impact, and historical data handling.

## 3. Defining Timestamps and Time Zones

A measurement can be wrong despite a right formula if data sources use different time bases. Align on:

- Standard time zone for storage and computation; typically store timestamps in UTC.
- Display time zone in reports and SLA clauses.
- Window start and end boundaries, including boundary inclusivity rules: whether start is inclusive and end is exclusive or inclusive.
- Which timestamp field is used: event occurrence time, server request receipt time, commit time, or collector ingestion time.
- How clock skew across clients, servers, databases, and telemetry pipelines is handled.

For business-outcome SLIs, commit time or completion time may fit better than collector log-receipt time. For latency SLIs, start and end marks must be consistent within the same measurement. If a transaction starts in one window and finishes in the next, specify whether it is assigned by start time, completion time, or another rule.

For instance, a checkout transaction starts at 23:59:59 and finishes at 00:00:02. Assigned by start time, the whole transaction falls in the old window. Assigned by completion time, it falls in the new window. Either rule works, provided you pick one and apply it consistently to prevent double counting or omissions.

In distributed systems, monitor clock skew and prefer reliable timestamp sources. Avoid using collector ingestion time as a proxy for event occurrence time if networks or queues can delay log delivery.

## 4. Defining the Denominator: Which Units Count?

The denominator should match the exact unit committed in the SLO. Common counting units:

| Unit | Denominator Includes | Example Usage |
|---|---|---|
| Request | All eligible requests received | API response ratio SLI |
| Business transaction | All eligible transactions initiated in scope | Checkout completion rate |
| Event | All events required to be processed per contract | On-time event processing rate |
| Synthetic probe | All validly scheduled and executed checks | Low-traffic services or multi-region checks |
| Time interval | All time units within the window | Minute- or second-level availability |

Do not use request count as the denominator for a transaction commitment if one transaction can trigger multiple requests. For example, a checkout might call the inventory API three times due to retries. Counting three calls as three transactions distorts business completion rates.

### 4.1. Logical Requests vs. Actual Attempts

Distinguish user-initiated logical requests from client- or service-layer attempts. If one logical request retries three times, two distinct measurements exist:

- User-boundary SLI: counts one logical request and evaluates its final outcome.
- Component-boundary SLI: counts each attempt to measure error rate, timeouts, or load handled by that component.

Both measurements are valuable, but never mix them in the same denominator. If a logical request fails after three attempts, an end-to-end SLI typically records one bad event; a component SLI might record three attempts—two failed and one succeeded.

### 4.2. Multi-Step Transactions

For business flows, define when a transaction becomes eligible for the denominator. For example, a checkout request counts only after passing authentication and contract input validation. From that point onward, if the service fails to check inventory, resolve payment, or save the order, the transaction still counts as a bad event under the checkout completion SLI.

If a transaction is validly cancelled by user choice, distinguish intentional cancellation from system-error cancellation. Never exclude all cancelled statuses from the denominator if some represent cancellations triggered by timeouts, dependency failures, or faulty processing.

## 5. Aggregation Rules and Avoiding Mean-Induced Bias

For request-ratio SLIs, standard aggregation sums total good events and total eligible events across the full window before dividing:

\[
\text{SLI}_{window} =
\frac{\sum \text{good events}}
{\sum \text{eligible events}}
\]

Do not take an unweighted average of per-minute or per-server ratios when traffic varies across groups.

Example:

| Group | Good Requests | Total Requests | Ratio |
|---|---:|---:|---:|
| Region A | 99 | 100 | 99% |
| Region B | 900 | 1,000 | 90% |
| Request-weighted aggregate | 999 | 1,100 | 90.82% |

The simple average of the two ratios is 94.5%, whereas the request-weighted ratio is 90.82%. When two regions have very different traffic volumes, simple averages fail to reflect actual event weights.

When fair evaluation across regions or tenants is needed, you do not have to collapse everything into one number. Report the overall SLI alongside critical slices separately. The overall SLI shows traffic-weighted experience; slices expose small cohorts suffering severe degradation.

For histogram latency, aggregate compatible buckets or distribution data. Never average per-server p95 values to produce a system-wide p95. Percentiles are not linearly additive; merge distributions or histograms before computing percentiles at the target scope.

## 6. Permitted Exclusions and Governance Principles

An exclusion is a case omitted from the denominator under a pre-defined rule. Exclusions are valid only when the case lies outside commitment scope or does not represent the chosen measurement unit. Never exclude an event merely because it lowers the SLI.

A sound exclusion rule must:

1. Be documented before data collection or evaluation.
2. Have an explainable business or technical rationale.
3. Have a reliable, verifiable identification signal.
4. Apply consistently across every window and comparison group.
5. Report excluded event counts and percentages separately.
6. Have an owner and an approval workflow for modifications.

### 6.1. Contractually Invalid Requests

Requests missing required fields, malformed, or failing input validation may be excluded from a business-success SLI if the SLI commits only to valid requests. The condition is that validation rules are published and functioning properly.

If validation fails because the system could not load schemas, reach the auth service, or returned out-of-contract errors, that may be a service failure and must not be excluded as bad user input.

### 6.2. Out-of-Scope Traffic

Internal test traffic, identified bots, health checks, or synthetic probes can be separated from real-user request SLIs if the commitment excludes them. However, synthetic probes can have their own SLI to verify readiness, especially on low-traffic services.

Avoid filtering traffic arbitrarily by User-Agent or IP when those signals can be spoofed or overlap with valid traffic. Use controlled identities or tags, and report excluded traffic volumes separately.

### 6.3. User-Initiated Cancellations

Users intentionally cancelling an operation before processing begins may sit outside a business-completion SLI. However, if users cancel because a request waited too long, timed out, or had unclear status, that reflects service quality and may need to be counted as bad.

To distinguish them, log cancellation reasons and processing state at cancellation time. Never assume every cancellation represents proactive user choice.

### 6.4. Pre-Announced Maintenance

An SLA may stipulate that pre-announced maintenance windows fall outside committed availability. When applied, document the schedule, notification method, affected capabilities, and reporting treatment. Internal SLOs may still track this duration to reflect real user experience.

Never add exclusion intervals retroactively after an incident. Unplanned maintenance or operational outages do not automatically become exceptions.

### 6.5. External Dependency Failures

This is the case most often excluded incorrectly. If your service fails to complete business work because a payment gateway, database, or external provider failed, users are still impacted. For end-to-end SLIs, those transactions usually remain in the denominator and are classified by actual outcome.

Maintain separate SLIs for dependencies to pinpoint root causes and responsibility boundaries. If an SLA explicitly excludes a specific dependency, apply the agreed clause accurately and report user impact separately; excluding it from SLA credits does not mean the outage never happened.

## 7. Handling Retries, Timeouts, and Duplicate Requests

Retries cause one business unit to appear as multiple technical calls. Without distinguishing them, SLIs can double-count or omit events.

For example, a client sends an order-creation request. The first call times out after the server already committed; the client retries with the same idempotency key and receives the created order. At the logical request level, this may be one successful transaction with high latency. At the attempt level, there is one timed-out attempt and one successful attempt. Clarify which SLI is being measured.

Practical rules:

- Use correlation IDs to link attempts belonging to the same logical request.
- Use idempotency keys or transaction IDs to identify the same business effect.
- Do not count each retry as a new user transaction when measuring business completion rate.
- For component SLIs, separately record attempt counts, retry rates, and attempt success rates.
- If a request lacks a final outcome due to unknown status, do not assume success or drop it from the denominator; apply published unknown-state rules.

A client-side timeout does not prove the server never executed the action. To classify accurately, reconcile commit state or transaction state using correlation keys. For payments, status lookup and reconciliation prevent resending transactions that create a second charge.

## 8. Late-Arriving, Duplicate, and Missing Telemetry

Telemetry pipelines can deliver data late due to networks, collectors, or queues. Computing SLIs immediately without rules for late data can cause recent window results to shift retroactively.

Distinguish:

- **Event time:** when the event actually occurred or committed.
- **Ingestion time:** when the measurement system received the event.
- **Processing time:** when the pipeline processed and aggregated the event.

For business-outcome SLIs, events generally must be assigned by chosen event time. Pipelines can wait for an allowable delay before finalizing reports or support updating windows as late data arrives. For closed SLA periods, publish a data-freeze cutoff and correction policy.

Duplicate events must be deduplicated using stable IDs or business keys. Do not deduplicate solely on matching payloads, because two valid requests can carry identical payloads while being distinct operations.

Missing telemetry does not equal good events. If a node stops emitting metrics, seeing zero errors from that node does not prove it is healthy. Track telemetry completeness metrics, active reporting sources, missing data intervals, and unknown states.

For a window with zero requests, request success ratio has no denominator and cannot be derived by division. Display `no data` or `insufficient traffic`, then rely on synthetic probes or time-based metrics where suitable. Never default an SLI to 100% when zero events occurred.

## 9. Template for Defining Windows, Denominators, and Exclusions

Before testing, complete a specification such as:

| Field | Question to Lock Down | Example |
|---|---|---|
| SLI Name | Which quality attribute is measured? | `successful_checkout` |
| Unit | Request, transaction, or event? | Logical checkout transaction |
| Denominator entry point | When does a unit become eligible? | Once valid request is accepted |
| Good event | Which conditions count as good? | Order in valid state and payment resolved within 2 seconds |
| Bad event | Which conditions count as bad? | Timeout, server error, wrong state, or over threshold |
| Window | Fixed or rolling? | 30-day rolling |
| Time boundary | Assigned by which timestamp? | Request acceptance timestamp |
| Time zone | Standard for storage and display? | Store UTC, report UTC+7 |
| Retries | Count logical or attempts? | End-to-end SLI counts one logical transaction |
| Exclusions | Which cases lie out of scope? | Out-of-contract requests; synthetic probes reported separately |
| Late data | How long to wait and how to update? | Wait until watermark before finalizing report |
| Missing data | How to handle absent telemetry? | Flag unknown and alert |
| Evidence source | Reconciled against what? | Gateway, traces, and order records |
| Owner | Who approves rule changes? | Service-owning team and SRE |

Hypothetical configuration example:

~~~yaml
sli:
  name: successful_checkout
  unit: logical_transaction
  eligible_when: valid_request_accepted
  good_when:
    - order_state_is_valid
    - payment_state_is_resolved
    - completion_latency_lte_2s
  window:
    type: rolling
    duration: 30d
    assignment_timestamp: request_accepted_at
  counting:
    retries: one_logical_transaction
    deduplicate_by: transaction_id
  exclusions:
    - invalid_request_by_api_contract
    - controlled_synthetic_probe
  late_events:
    use_event_time: true
    reporting_watermark: defined_by_pipeline
  missing_telemetry: unknown_and_alert
~~~

This is an illustrative structure, not a mandatory schema for a specific tool. Values such as late-data wait windows, latency limits, and exclusions must fit the actual system. In particular, avoid generic exclusions like `external_error` if they could wipe dependency-induced failures from the denominator.

## 10. Process for Verifying Measurement Before Using for SLOs

Even a sound specification needs data verification. Test sequentially:

1. **Create a canonical event suite:** prepare success, timeout, server error, invalid request, retry, cancellation, duplicate, and unknown-state cases.
2. **Calculate expected results manually:** mark which events enter the denominator, which are good/bad, and which window receives each event.
3. **Run measurement pipeline:** feed the suite through your actual metrics or reporting pipeline.
4. **Reconcile:** compare input counts, good, bad, excluded, and unknown counts against manual calculations.
5. **Test late data:** send events after a window has aggregated and verify update or period-lock rules.
6. **Test duplicates:** resend the same event ID and confirm the denominator does not increment twice.
7. **Test missing telemetry:** cut off one source and confirm dashboards show missing data rather than inflating SLIs artificially.
8. **Test multiple load levels:** repeat under low and high traffic to verify weighted aggregation.
9. **Archive specification and evidence:** save definition version, queries, test dataset, reconciliation results, and approvers.

### Example Checkout Event Suite

| Transaction ID | Scenario | In Denominator? | End-to-End SLI Outcome |
|---|---|---:|---|
| TX-01 | Order and payment finish on time | Yes | Good |
| TX-02 | Timeout before payment status is resolved | Yes | Bad or unknown per published rules; requires reconciliation |
| TX-03 | Request missing required field rejected by validation | No, if SLI applies only to valid requests | Excluded with rationale |
| TX-04 | Inventory dependency returns 5xx error | Yes | Bad |
| TX-05 | Client retries with same idempotency key and gets committed result | One logical transaction | Evaluate final outcome and full transaction latency |
| TX-06 | Scheduled synthetic probe | Not in live-traffic SLI; has separate probe SLI | Reported separately |
| TX-07 | No telemetry from serving node | Do not auto-classify as good | Unknown; investigate data completeness |

Unknown states must be managed explicitly. For SLOs, organizations can stipulate how unknowns are handled in reporting and alerts, but should never silently drop them. If unknown volume exceeds threshold, measurement may lack sufficient reliability to conclude SLO compliance.

## 11. Applying in Soak Testing and Fault Injection

In soak testing, measurement windows must be long enough to catch resource leak trends, steadily growing queues, or periodic degradation. Save metrics across sub-intervals and aggregate per defined windows. Taking only one snapshot at test end can miss when the SLI first began degrading.

In fault injection, record exact timestamps for fault start, fault end, and system recovery. Analyze separately:

- Baseline window prior to fault injection.
- Active fault window.
- Recovery and queue-drain window.
- Post-check window confirming data convergence.

Do not collapse everything into one single ratio if your goal is understanding each phase’s impact. Whole-test SLIs remain useful for total impact, yet phase-level slices are needed to explain results.

For example, in a 60-minute test with a 5-minute fault injection, the overall SLI may stay high due to 55 normal minutes. The report must highlight the SLI during the 5 faulted minutes, affected transaction counts, detection time, and recovery time. If long-term SLOs use a 30-day window, a 60-minute test cannot by itself prove a 30-day target; it provides evidence of behavior within the scenario.

For failover, classify events as good only when functionality truly returns per contract. Newly restarted processes or green health checks are insufficient if requests still fail, data remains unsynced, or queues cannot drain.

## 12. Measurement Design Mistakes to Avoid

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Changing windows after seeing results | Breaks comparability and can hide outages | Version definitions and state effective dates |
| Averaging per-minute ratios | Ignores traffic volume differences | Sum good and eligible counts before dividing |
| Counting retries as new transactions | Distorts user-level denominators | Correlate attempts by logical request or transaction ID |
| Excluding dependency errors | Hides actual impact on users | Keep in end-to-end SLIs; classify root causes separately |
| Treating missing data as success | Creates artificially high SLIs | Mark unknown and track telemetry completeness |
| Leaving time zones and window edges undefined | Events can double-count or drop | Use unified timestamps and boundary rules |
| Reporting only global ratios | Hides issues in small regions or tenants | Report critical slices alongside totals |
| Excluding maintenance after an incident | Turns exceptions into compliance evasion | Apply only pre-agreed exclusions |
| Mixing requests and transactions | Measurement unit loses consistency | Pick the unit matching the commitment |
| Locking reports before all data arrives | SLIs shift unpredictably | Define watermarks and data-freeze cutoffs |

## 13. Pre-Publication Checklist for SLIs/SLOs

- [ ] Measurement unit matches commitment: request, transaction, event, probe, or time.
- [ ] Exact point at which units enter the denominator is defined.
- [ ] Clear rules exist for good events, bad events, and unknown states.
- [ ] Calendar or rolling window, length, and boundary marks are published.
- [ ] Time zone, event time, ingestion time, and clock-skew handling are clear.
- [ ] Logical requests are separated from attempts and retries.
- [ ] Duplicate events are identified via stable IDs.
- [ ] Exclusion list includes rationale, identification signal, and owner.
- [ ] Dependency errors remain reflected in end-to-end SLIs when impacting users.
- [ ] Excluded event counts and unknown counts are reported separately.
- [ ] Late data, missing data, and zero-traffic windows have handling rules.
- [ ] Ratio aggregation uses proper weighting; percentiles derive from suitable distributions.
- [ ] A canonical event suite verified measurement pipeline outputs.
- [ ] SLI/SLO definitions are versioned with change history.

A trustworthy SLI depends on how time, measurement units, and denominators are defined. Windows establish when quality is assessed; denominators define which events must be accounted for in measurement; exclusion rules set valid boundaries on commitments. When these three elements are defined upfront, reliability testing can compare baseline, fault, and recovery phases accurately while providing clear evidence to evaluate SLOs.
