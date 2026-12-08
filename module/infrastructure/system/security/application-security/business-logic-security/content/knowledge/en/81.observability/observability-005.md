# Abuse metric — Measuring signs of business logic abuse

## 1. What questions must an abuse metric answer?

An **abuse metric** is an indicator designed to observe signs that a business capability is being misused, bypassing rules, or producing unauthorized effects. Examples include repeated self-approval of refunds, attempting to alter server-calculated prices, accessing objects outside authorization scope, or regenerating an effect via duplicate requests.

A useful metric must connect the signal to a **specific business rule**. Rising request volume, rising HTTP errors, or rising retry counts do not by themselves prove abuse.

In the business logic security module, the goal is to know:

- Which rules are people attempting to bypass?
- How many times have controls blocked attempts?
- Did any effect actually violate an invariant?
- Which actions, channels, or object groups concentrate the signal?
- Is there enough data to investigate without putting sensitive identities into the metric system?
- When there are no alerts, is it because no signs occurred or because the observation path broke?

Metrics are aggregate data for detection and monitoring. They do not replace authorization checks, transactions, idempotency, or audits. Nor do they automatically determine malicious intent: a buggy old client can generate the exact same denial code as intentional price tampering.

## 2. Running example: abusing the refund feature

Suppose a refund may only be approved when:

1. It is in the `PENDING_APPROVAL` state.
2. The actor has tenant- and object-level authorization.
3. The creator does not self-approve.
4. The approved amount matches authoritative data.
5. One command produces only the permitted number of effects per the business contract.

The following situations may arise:

| Situation | What the system observes | Initial interpretation |
|---|---|---|
| Creator attempts self-approval 40 times | Increase in `SELF_APPROVAL` denial decisions | Sign of attempting to bypass a rule; no unauthorized approval occurred |
| Client sends amount differing from server | Increase in `AMOUNT_MISMATCH` denials | Could be tampering or a client holding stale data |
| User swaps refund ID to another tenant | Increase in `OBJECT_SCOPE_DENIED` denials | Check permissions and object-access patterns |
| Client retries due to timeout | Increase in returned idempotency results | Likely normal recovery mechanism behavior |
| Two payment entries share one business reference | Duplicate effect detected in authoritative data | Possible actual invariant violation; verify and remediate quickly |
| Denials spike after a deployment | Reason codes shift by client or policy version | Possible deployment bug, permission change, or abuse |

A dashboard showing only total HTTP 403s mixes many distinct scenarios. A dashboard showing only HTTP 500s can miss price tampering rejected with HTTP 400, or an invalid effect returned with HTTP 200.

The starting point must be check outcomes and business effects, not network response codes alone.

## 3. Distinguishing attempts, decisions, and effects

This step is essential to avoid counting accurate data yet drawing wrong conclusions.

### 3.1. Execution attempt

A request or a message delivery can be an attempt. Define the boundary: gateway intake, entering a command handler, or starting message processing.

In this example, an attempt is counted upon entering the selected business handler. Retrying back into the handler counts as a new attempt. A request blocked at the gateway may appear in another security metric without automatically entering this one.

### 3.2. Policy decision

An attempt can lead to an `ALLOW` or `DENY` decision on an action and object. Systems run many internal checks, so specify clearly whether the metric counts:

- The final decision for the action, or
- Each individual rule evaluation.

Do not mix the two units in the same metric. If each request runs five rules and every rule increments the final-decision counter, the denominator becomes inflated.

`ERROR` or `UNKNOWN` when policy cannot be evaluated must also never silently turn into `DENY`. Processing behavior may still reject the operation by design, yet the "unable to evaluate" signal must remain separate from "evaluated and denied."

### 3.3. Committed business effect

An `ALLOW` decision does not prove the effect succeeded. A transaction can roll back, an update can conflict, or a payment step may still be pending.

Committed effects must rely on authoritative data sources or events bound consistently to the commit—for example, a committed refund state transition and a payment command recorded with a business identifier.

Do not add returned cached results into new approval counts.

### 3.4. Actual invariant violation

Distinguish clearly:

~~~text
Blocked for attempting self-approval
    differs from
An approval already exists where creator is also approver

Redelivering the same message
    differs from
Two unauthorized effects occurred for the same business item
~~~

A metric for actual violations must state its verification source and confirmation criteria. If cross-check data is delayed or incomplete, record a separate suspected signal rather than immediately labeling it `CONFIRMED`.

Having many blocked attempts shows controls worked on those attempts. It does not prove every execution path is safe.

## 4. Building a metric catalog with clear contracts

The table below is an illustrative design. Metric names and labels are application-defined, not a mandatory naming set.

| Metric | Type | Unit counted or measured | Suggested bounded labels |
|---|---|---|---|
| business_command_attempts_total | Counter | One entry into the business handler within defined scope | operation, channel |
| business_policy_decisions_total | Counter | One completed final decision evaluation | operation, decision, reason |
| business_attempt_outcomes_total | Counter | One observed outcome at end of processing at measurement boundary | operation, outcome |
| business_effects_total | Counter | One committed effect recorded from defined source | operation, effect |
| business_idempotency_events_total | Counter | One idempotency check outcome | operation, result |
| business_invariant_violations_total | Counter | One verified actual violation, deduplicated | invariant |
| abuse_pipeline_lag_seconds | Gauge | Current evaluation path latency by defined calculation | pipeline |
| abuse_detector_errors_total | Counter | One detector processing error | stage, error_class |

Example value sets:

~~~text
operation:
  refund.approve
  order.change_price
  payment.execute
  OTHER

decision:
  ALLOW
  DENY

reason:
  POLICY_ALLOW
  SELF_APPROVAL
  OBJECT_SCOPE_DENIED
  INVALID_STATE
  AMOUNT_MISMATCH
  DELEGATION_SCOPE_DENIED
  OTHER

outcome:
  COMMITTED
  REPLAYED_RESULT
  DENIED
  ACCEPTED_PENDING
  FAILED
  UNKNOWN

idempotency result:
  NEW
  REPLAY
  PAYLOAD_CONFLICT
  IN_FLIGHT
~~~

These sets are illustrative. Every system must define its own metric meanings and emission points.

### 4.1. Counters must be read over intervals

A counter is a cumulative total, not the event count of the current minute alone. To analyze a window, use increases or rates and handle process restarts according to your observability tool.

Do not take the cumulative value since startup and compare it directly against a "per 10 minutes" threshold. If data is missing or counter resets are unhandled, results can be wrong.

### 4.2. Totals do not have to be equal

Attempts, decisions, and effects can legitimately differ:

- An attempt failed before policy evaluation.
- An attempt received an already-stored result.
- An asynchronous command was accepted without producing an effect yet.
- An allow decision rolled back.
- A business step produced multiple effect types permitted by the model.

Do not use a simple equality check between totals to conclude data loss. Understand each metric's contract and expected relationships among them.

## 5. Choosing labels without creating observability vulnerabilities

### 5.1. Use only finite, controlled value sets

Every label combination can create a distinct time series. Labels with unbounded values drive up memory, storage, and query cost.

Never use the following directly as aggregate metric labels:

- User IDs, emails, or phone numbers.
- Refund IDs, order IDs, or business references.
- Request IDs, trace IDs, or idempotency keys.
- Raw URLs containing object IDs.
- Raw IP addresses or User-Agents.
- Client-entered reasons or arbitrary exception text.
- Tenant IDs when tenant count is large, grows continuously, or can be created from untrusted sources.

Even hashed IDs can create unbounded cardinality. Hashing data does not reduce the number of distinct time series.

Use normalized operations, route templates, channels from a fixed set, and server-generated reason codes. Classify unfamiliar values into `OTHER` with a signal tracking mapping gaps rather than turning them into new labels.

### 5.2. Avoid building the full Cartesian product unnecessarily

Suppose you have 20 operations, 10 reasons, 5 channels, 6 outcomes, 8 regions, and 4 client versions. One metric carrying all labels can yield huge combination counts even when each individual set is finite.

Split observability questions into appropriate metrics. Decision metrics do not always need transaction outcomes; idempotency outcome metrics do not always need every policy reason.

To compare by policy version, use deployment annotations or query detailed events. Do not attach every commit hash or release version onto all metrics by default.

### 5.3. Actor-level analysis belongs in a different layer

Detecting one actor probing many objects typically requires detailed events or stateful windowed aggregators. Do not solve this by adding `actorId` to global counter labels.

An architecture typically separates:

~~~text
Aggregate metrics:
    Detect anomalous operations or reason classes

Structured events:
    Analyze actors, tenants, objects, and action sequences

Authoritative audits:
    Cross-check decisions, commits, and investigative evidence
~~~

If using pseudonymous identifiers to group actors, manage linkability, query permissions, and key lifecycle. Simple hashes of predictable IDs do not protect identities by themselves. Rotating keys or identifiers mid-window can also split analysis chains; make that a deliberate choice.

## 6. Ratios, denominators, and measurement windows

### 6.1. Denial ratios must have matching denominators

For the `refund.approve` action:

~~~text
blocked_self_approval_ratio =
    DENY decisions with reason SELF_APPROVAL in window
    /
    total ALLOW or DENY decisions for refund.approve in the same window
~~~

The denominator must share the same action scope, time range, and data source. Do not divide blocked self-approvals by total system requests: catalog read traffic will drown out the signal.

Also do not use total committed effects as the denominator for a denial decision ratio without explaining the semantic difference.

If there are zero decisions, the ratio is **insufficient data to compute**, not proof that the abuse rate is 0. Dashboards can show `N/A` and sample count 0.

### 6.2. Example query from normalized events

Suppose `normalized_policy_decision` has exactly one row per final decision, deduplicated by event ID. Illustrative SQL using application-supplied time parameters:

~~~sql
SELECT
    SUM(
        CASE
            WHEN decision = 'DENY'
             AND reason_code = 'SELF_APPROVAL'
            THEN 1 ELSE 0
        END
    ) AS blocked_self_approval,
    COUNT(*) AS evaluated_decisions,
    1.0 * SUM(
        CASE
            WHEN decision = 'DENY'
             AND reason_code = 'SELF_APPROVAL'
            THEN 1 ELSE 0
        END
    ) / NULLIF(COUNT(*), 0) AS blocked_self_approval_ratio
FROM normalized_policy_decision
WHERE operation = :operation
  AND decided_at >= :window_start
  AND decided_at < :window_end
  AND decision IN ('ALLOW', 'DENY');
~~~

Here `operation` is passed as `refund.approve`. Exact parameter binding syntax depends on the data-access library; the example only illustrates the aggregation.

Half-open intervals `[start, end)` keep adjacent windows from double-counting events on boundaries. When events arrive late, define when windows are adjusted and when numbers are considered finalized.

### 6.3. Use absolute counts and ratios together

| Illustrative window | Blocked self-approvals | Evaluated decisions | Ratio |
|---|---:|---:|---:|
| A | 40 | 200 | 20% |
| B | 40 | 10,000 | 0.4% |
| C | 2 | 2 | 100% |
| D | 0 | 0 | Cannot compute |

A has a notable ratio. B still has 40 attempts of the same kind even though legitimate traffic diluted the ratio. C has a very high ratio on a tiny sample. D does not prove zero abuse was observed.

Look at count, ratio, sample size, and concentration by actor or object in the detailed analysis layer.

### 6.4. Distinct counts also need definitions

"Number of actors showing signs" differs from "number of blocked attempts." One person retrying repeatedly does not equal many independent people.

However, distinct actor counts also have limits:

- Only verified identities should count as verified actors.
- An attacker can use multiple accounts.
- An integration can use one service principal for many end users.
- Approximate distinct sketches have error margins and do not pinpoint specific identities.

If using approximate structures to save resources, state error bounds and usage limits. Never use an approximate estimate as sole evidence to lock out a specific person.

## 7. Signal groups requiring dedicated design

### 7.1. Business invariant probing

Examples: self-approval, amount tampering, invalid state transitions.

Signals can include blocked decisions by reason, growth rates, and sequences of tries across multiple objects. Keep reason codes specific enough to investigate without leaking sensitive data through the API.

An `INVALID_STATE` decision can also come from a client holding stale data or two legitimate tasks racing concurrently. Never name a metric like `fraud_user_total` based on that single decision alone.

### 7.2. Object-level authorization abuse

One actor repeatedly probing objects outside tenant scope can be more noteworthy than isolated not-found errors.

Aggregate metrics show trends in `OBJECT_SCOPE_DENIED`. The event layer analyzes distinct object counts, ID sequences, actors, and related links.

Do not load unauthorized object data just to enrich signals. Record format-validated requested identifiers and scope-check outcomes; never log data of objects the actor is unauthorized to read just to populate a dashboard.

### 7.3. Replays and idempotency conflicts

`REPLAY` is typically the expected outcome of a retry. `PAYLOAD_CONFLICT`, such as the same key with different content, means something very different from an identical-content replay.

Rising replay rates alongside timeouts and network latency point to infrastructure issues. A series of keys conflicting across varied payloads may require deeper inspection.

Metrics must separate the two. Never treat every message redelivery as a "duplicate attack" count.

### 7.4. Post-commit actual violations

Examples:

- Two disallowed ledger entries sharing a business reference.
- Refunds exceeding the maximum allowed by authoritative data.
- An approval existing in violation of defined separation-of-duties rules.
- An effect occurring without a valid decision or command per design.

This signal class normally warrants a different priority than blocked attempts. Still, confirm data completeness, rule accuracy, and avoid counting the same violation repeatedly across scans.

A periodic scan re-detecting the same pair of entries must not increment a "new violations" counter indefinitely. Use stable violation IDs or finding-lifecycle state tracking.

## 8. Placing measurement points properly in business flows

~~~mermaid
flowchart TD
    A["Attempt enters handler"] --> B["Authenticate and verify scope"]
    B --> C["Evaluate policy and invariants as needed"]
    C --> D{"Decision"}
    D -- "Deny" --> E["Record DENY decision and attempt outcome"]
    D -- "Allow" --> F["Process business logic or return stored result"]
    F --> G{"Outcome"}
    G -- "Replay" --> H["Record REPLAYED_RESULT, do not increment new effects"]
    G -- "Pending" --> I["Record ACCEPTED_PENDING"]
    G -- "Rollback or error" --> J["Record FAILED or UNKNOWN accurately"]
    G -- "Commit" --> K["Persist changes and consistent event"]
    K --> L["Aggregate committed effects"]
    E --> M["Aggregate metrics and analytical events"]
    H --> M
    I --> M
    J --> M
    L --> M
~~~

The diagram is a conceptual flow. Idempotency lookup ordering and check sequencing can vary by design. Before returning a cached result, still check current permission to receive that result within the corresponding scope. Never let replay bypass object-level authorization.

### 8.1. Denial decisions must not vanish on rollback

If a decision record sits inside the same transaction and that transaction rolls back on denial, the signal can disappear. Use a dedicated observation path for the denial branch, such as a separate journal or pipeline with defined guarantees.

In-memory counters help quick observation but are not durable evidence. Know which counts process crashes can lose.

### 8.2. Successful effects must not be counted before commit

Incrementing `business_effects_total` right before calling `save` can count rolled-back transactions. For asynchronous processing, HTTP 202 is likewise not a completed effect.

When counts must tie tightly to commits, persist events in an outbox inside the same transaction as business data, then aggregate from committed events or reconcile against authoritative data.

### 8.3. At-least-once delivery can double-count metrics

An outbox does not automatically give exactly-once counting semantics everywhere. Publishers or consumers can receive the same event more than once.

If a consumer increments an in-memory counter and then writes "processed event ID," crashing between those two steps can double-count or drop counts. For durable rollups, use deduplication and rollup updates with appropriate atomicity, or an equivalent checkpoint-and-recovery design.

You can choose two service tiers:

- Near-real-time operational metrics with known error margins and limits.
- Reconciliation numbers or higher-accuracy evidence from durable rollups and authoritative data.

Never call a best-effort counter "exact fraud amount" or "absolute violating transaction count."

## 9. Structured events for investigation

A minimal decision event might look like:

~~~json
{
  "schemaVersion": 1,
  "eventId": "decision-5f21",
  "eventType": "BUSINESS_POLICY_DECISION",
  "decidedAt": "2026-11-22T08:15:30Z",
  "operation": "refund.approve",
  "decision": "DENY",
  "reasonCode": "SELF_APPROVAL",
  "actorReference": "actor-ref-731",
  "tenantReference": "tenant-ref-26",
  "resourceReference": "refund-ref-420",
  "commandId": "command-882",
  "requestId": "request-391",
  "policyVersion": "refund-approval-v7",
  "sourceService": "refund-api"
}
~~~

References may be internal identifiers or pseudonyms per design. They still require protection; renaming a field to `reference` does not make data harmless.

From this event, metrics take only bounded fields like `operation`, `decision`, and `reasonCode`. Actor, tenant, resource, and request IDs stay in the access-controlled detailed query layer.

Do not log access tokens, session cookies, passwords, OTPs, raw authorization headers, or full request bodies "for later analysis." Those increase exposure risks while remaining unnecessary for most abuse-detection questions.

### 9.1. Server-side normalization

The illustrative Java code below demonstrates label bounding only, not a concrete pipeline or metric library implementation:

~~~java
enum AbuseReason {
    POLICY_ALLOW,
    SELF_APPROVAL,
    OBJECT_SCOPE_DENIED,
    INVALID_STATE,
    AMOUNT_MISMATCH,
    DELEGATION_SCOPE_DENIED,
    OTHER
}

AbuseReason toMetricReason(PolicyReason internalReason) {
    return switch (internalReason) {
        case ALLOWED -> AbuseReason.POLICY_ALLOW;
        case APPROVER_IS_REQUESTER -> AbuseReason.SELF_APPROVAL;
        case RESOURCE_OUTSIDE_SCOPE -> AbuseReason.OBJECT_SCOPE_DENIED;
        case STATE_NOT_APPROVABLE -> AbuseReason.INVALID_STATE;
        case CLIENT_AMOUNT_DIFFERS -> AbuseReason.AMOUNT_MISMATCH;
        case DELEGATION_NOT_PERMITTED ->
            AbuseReason.DELEGATION_SCOPE_DENIED;
        default -> AbuseReason.OTHER;
    };
}
~~~

`PolicyReason` is an application-defined type. Never take a client-sent reason string straight into labels. Normalization does not remove the need to keep suitable detailed reasons in restricted audits or events.

### 9.2. Event sources must have clear trustworthiness

Clients can emit fake telemetry. A message on a broker is also not trustworthy by default if producer permissions are overly broad.

Metrics on server decisions must be emitted by authoritative components, with protected forwarding paths and separation from client self-reported data. When merging sources, avoid double-counting the same decision at both gateway and backend.

## 10. Designing detection conditions and thresholds

### 10.1. Start from questions and hypotheses

Example hypothesis: "A refund feature is seeing more self-approval attempts than usual."

An illustrative rule might require within a 10-minute window:

~~~text
blockedSelfApproval >= 30
AND evaluatedDecisions >= 100
AND blockedSelfApprovalRatio >= 0.20
~~~

These numbers only illustrate combining volume, sample size, and ratio. They are not recommended thresholds for all systems.

Sustaining across multiple evaluations can reduce noise, though it increases detection latency. For verified actual-impact violations, designs may require immediate response without waiting for high volume.

### 10.2. A single system-wide threshold can miss many attack patterns

- **High volume masking ratios:** heavy legitimate traffic keeps denial ratios low even as bad attempts rise.
- **Slow and prolonged:** short windows contain few events while multi-hour sequences are significant.
- **Distributed:** multiple accounts or channels split the behavior.
- **Low volume:** a few high-value impacts fall below count thresholds.
- **Denominator manipulation:** untrusted sources send valid-looking requests to dilute ratios.

Therefore, you may need both short and long windows, absolute counts, ratios, concentration metrics, and real-impact signals. No single formula covers all scenarios.

### 10.3. Baselines need context

Comparisons against normal levels can account for hour of day, day of week, campaigns, or channel groups. However, baselines can also be poisoned by ongoing incidents or pre-existing abuse.

Manage baseline training periods, track policy changes, and avoid letting auto-adaptation mask broken invariants. A creeping upward trend does not become safe merely because a detector got used to it.

During client releases or permission changes, denials can rise legitimately or due to bugs. Deployment markers aid root-cause analysis; do not silence all alerts solely because a release is underway.

### 10.4. Alerts must be actionable

A useful alert should indicate:

- The anomalous action and reason group.
- Time window, count, ratio, and denominator.
- Latency or data-health status.
- Whether this is a blocked-attempt signal, suspected impact, or verified violation.
- Link to access-controlled investigative queries.
- Owning team and initial verification steps.

Avoid dumping lists of user IDs, emails, or sensitive request payloads into broad alert channels. Do not send hundreds of alerts for one event burst; group or deduplicate alerts per defined criteria while preserving investigation history.

## 11. Observing the detection system itself

"Zero abuse seen" can mean no signals occurred, yet it can also mean producers stopped emitting, consumers broke, or data is arriving late.

Monitor at minimum:

| Health signal | Risk detected |
|---|---|
| Input event volume vs. handler volume per contract | An execution path is not emitting data or events are dropping |
| Lag from `decidedAt` to evaluation time | Alerts reflect too far in the past |
| Parse, schema, or reason-mapping errors | New events are being dropped or misgrouped |
| Outbox and queue backlogs | Decisions exist but have not reached the detector |
| Duplicate event ID rate | Redeliveries are distorting counts if unhandled |
| Records dropped due to invalid timestamps | Clock or time-source issue |
| Operation and channel coverage | Observing API while missing workers or admin flows |
| Query and alert evaluation status | Metrics exist yet rules fail to run |

Do not sample arbitrarily and treat counts as complete data. If keeping only a fraction of events, know the sampling policy and error bounds. Trace-based sampling can drop an entire rare sequence; outcome-skewed sampling can bias denial ratios.

For rare, high-consequence invariants, use an appropriate durable recording source instead of relying on sampled debug logs.

When data is missing, dashboards should show unknown status or insufficient coverage. Filling in 0 creates a false sense of security.

## 12. From signal to investigation and response

A practical handling flow may include:

1. Confirm the alert uses the right window, denominator, and non-stale data.
2. Check for recent releases, policy edits, timeouts, or integration failures around that time.
3. Determine whether the signal is blocked attempts or committed effects.
4. Query detailed events within permitted scope to see concentration, object sequences, and verified actors.
5. Cross-check authoritative audits, state, and ledgers when confirming impact.
6. Choose responses matching confidence level and blast radius.
7. Document findings to tune rules and business controls.

A rising system-wide denial rate is insufficient basis to auto-lock all accounts. If automated responses like throttling or step-up authentication exist, independently design their conditions, scope, duration, recovery path, and side-effect monitoring.

For violations that already produced effects, priorities can also include halting ongoing impacts, preserving evidence, and remediating business data via authorized processes. Metrics do not replace authority to modify transactions.

## 13. Test scenarios during implementation

The following scenarios guide test design for a real system; illustrative code in this lesson is not a deployed implementation.

| Scenario | What to verify |
|---|---|
| One request runs multiple rules | Increments only one final decision if the metric contract specifies so |
| Policy cannot be evaluated | Not silently classified as an evaluated denial |
| ALLOW yet transaction rolls back | Committed effects do not increment |
| API accepts async work | Records `ACCEPTED_PENDING`, does not record completed effect |
| Valid retry returns cached result | Increments replay signal properly, does not increment new effects |
| Same key with different payload | Distinguishes `PAYLOAD_CONFLICT` from normal replay |
| Same event delivered twice | Rollup or detector does not count two new violations for the same evidence |
| One violation appears across multiple scans | Deduplicating ID or state prevents repeat counting |
| No decisions in window | Ratio is not interpreted as 0% proof of safety |
| Actor sends arbitrary reasons and URLs | Does not create unbounded label values |
| Two tenants have investigative data | Query permissions do not leak data across tenants |
| Pipeline stalls or lags | Health signal triggers rather than silent dashboards |
| Metric-emitting process restarts | Window calculations handle resets per tool contract |
| Legitimate traffic surges | Not relying solely on a diluted ratio |
| Slow or distributed attack | Also checks long windows and sequence-analysis layer |
| Old client causes `AMOUNT_MISMATCH` | Error source can be analyzed without defaulting to fraud conclusion |
| Out-of-order events arrive | Windows and figures adjust per defined rules |
| Sampling or dropped events | Error margins and coverage shown rather than claiming complete absolutes |

Beyond checking that counters increment, reconcile against actual business outcomes. A test may reveal metrics recorded an effect despite a database rollback—that is an observability semantic bug, not merely a dashboard bug.

## 14. Abuse metric design checklist

Before adding an indicator to dashboards or alerts, answer:

1. Which invariant, object-level authorization, or abuse pattern does it tie to?
2. Is the count unit an attempt, a decision, an effect, or a verified violation?
3. Is emission before or after commit, and does the denial branch disappear on rollback?
4. How are retries, replays, duplicate deliveries, and re-scans handled?
5. Does the denominator match the numerator's scope, window, and data source?
6. Are labels bounded and free of sensitive identifiers?
7. Can details be investigated via events and audits without broadening access?
8. Do thresholds account for volume, ratio, sample size, baseline, and detection time?
9. Are missing or delayed pipeline data surfaced explicitly?
10. Do alert recipients know what to verify and within what scope to respond?

An abuse metric has value when operators understand precisely what it measures, what it does not prove, and how to go from signal to evidence. Properly placed, it helps detect rule-bypass attempts and real-world impacts while verifying whether transaction, state machine, authorization, and idempotency controls operate as designed.
