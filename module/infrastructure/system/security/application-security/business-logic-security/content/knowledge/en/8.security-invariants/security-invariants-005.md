# Invariant monitoring

A system may have authorization guards, transactions, and data constraints yet still need to detect when rules are broken via new write paths, deployment bugs, operational tasks, or cross-service drift. Conversely, a dashboard reporting no errors does not prove rules are holding if monitoring data has stopped updating.

**Invariant monitoring** is observing and evaluating business or security conditions over actual state, decisions, and effects. The goal is timely detection of violations or missing evidence, providing investigation data, and supporting controlled responses.

In the **Security Invariants** chapter, this lesson focuses on monitoring rules related to approvals, pricing, object-level authorization, transactions, idempotency, and resource limits. The running example is monitoring refunds and refund commitments, as it clearly shows the need for consistent data, asynchronous handling, and distinguishing violations from unknown states.

## 1. Monitoring, enforcement, and audit serve different roles

| Mechanism | Primary question | Example |
| --- | --- | --- |
| Enforcement | Should this effect be allowed to happen? | Refuse reservation when refund budget is insufficient |
| Audit | What happened and to which principal is it attributed? | Record requester, amount, decision, and related transaction |
| Invariant monitoring | Does observed state or effect satisfy the rules? | Detect confirmed refunds plus active reservations exceeding limit |
| Operational monitoring | Are components running with enough capacity? | Worker stopped, backlog growing, or database slowing down |
| Anomaly detection | Does behavior deviate from typical patterns? | Sudden spike in refunds on a group of accounts |

These mechanisms complement each other. Monitoring does not replace proactive enforcement points, and an audit row alone does not prove an invariant was preserved.

A post-commit check can detect a violation without rolling back already-executed effects. If a check runs before commit and blocks invalid writes, it participates in enforcing the invariant rather than merely observing it.

### 1.1. Do not equate violations with suspicious signals

Frequent rejections may signal an attack, a buggy client, or user mistakes. They do not prove money was refunded beyond the limit.

Conversely, even a single verified record violating a hard condition can be critical despite a very low system-wide error rate. Do not wait for a high count of violations before acknowledging a rule is not being preserved.

## 2. Turning an invariant into a monitoring contract

A monitor is useful only when you know precisely what it evaluates and within what scope conclusions hold.

| Contract element | What to specify |
| --- | --- |
| ID and purpose | Which rule and which asset are protected |
| Predicate | Concrete condition or relation that must hold |
| Scope | Organization, object, currency, operation type, or period |
| Authoritative sources | Which tables, decision records, events, or external confirmations |
| Time boundary | At commit, at decision, after a processing milestone, or within what deadline |
| Required completeness | Which data pieces must be present to conclude |
| Allowed lag | Why lag exists and when data must converge |
| Evaluation states | Pass, violation, pending, insufficient data, or out of scope |
| Evidence | Which values, versions, and links to retain |
| Response | Who handles it, what to verify, and whether any scoped auto-block is allowed |

Weak example:

> Alert when refunds have issues.

Concrete example:

> For each payment and currency in the chosen model, verify at a consistent snapshot that total refunded plus total currently reserved does not exceed the refund limit. If source data is missing or snapshot completeness is unknown, do not conclude pass.

The contract must also distinguish event occurrence time, recording time, monitor read time, and alert emission time. A single timestamp rarely suffices to explain lag.

## 3. Example: monitoring refund limits

Suppose the system has refund limit `P`, confirmed successful refund total `F`, and currently reserved total `R` for a payment.

Arithmetic invariants:

```text
P >= 0
F >= 0
R >= 0
F + R <= P
```

Refunds with undetermined outcomes may still need to hold budget. In this example, `RESERVED`, `SUBMITTING`, and `UNKNOWN` states all count toward `R`. `SUCCEEDED` counts toward `F`. `FAILED_FINAL` no longer holds reservation once sufficient termination grounds exist per contract.

This example does not model chargebacks or adjustments reducing the limit after commitments exist. If supported, the monitor must apply corresponding transition rules and policies.

### 3.1. Three distinct monitoring questions

| Question | Required data | Meaning of result |
| --- | --- | --- |
| Does balance violate `F + R <= P`? | Balance record at a consistent boundary | Detects arithmetic violation at that source |
| Does balance match the operation ledger? | Balance and canonical operation states | Detects drift between counters and details |
| Do actual refunded funds match external sources? | Operations and provider evidence | Detects divergence in real-world effects |

These three questions do not replace each other. A self-consistent counter that misses an out-of-band refund still fails to reflect actual effects.

If balance and operation ledger are controlled by the same writer, reconciling them catches many bugs yet is not fully independent evidence against compromise of that writer.

## 4. Categories of rules to monitor

### 4.1. State invariants

Evaluated on a state with clear semantics:

- Counters are non-negative.
- Total commitments do not exceed limits.
- Orders authorized for payment reference a valid decision under the model.
- Reservations belong to the right payment and currency.

### 4.2. Transition or decision invariants

Evaluated from prior state, action, and resulting state:

- Only appropriate decisions grant a payment intent.
- Material content edits invalidate approval per policy.
- Completion results are applied only once.
- Service commands do not expand the initiator's organization scope.

These rules typically require versioned events or stored decision records. Inspecting current state alone may miss whether an invalid transition happened and was later overwritten.

### 4.3. Reconciliation rules

Compare different representations of the same truth:

- Counters and reservation ledger.
- Internal operations and provider transactions.
- Approval decisions and intent terms.
- Business state and mandatory standardized audit.

### 4.4. Timing conditions

A long-lived reservation may need attention. Know whether it is a timing contract breach, an operational target miss, or just a signal to inspect.

"Never exceed the limit" is a safety property. "Every job completes within a deadline" is a time-bounded liveness requirement. You can monitor both, yet should not label every slow job a confirmed financial violation.

## 5. Where to place monitors and what can they see?

Designs typically combine multiple approaches:

```mermaid
flowchart LR
    C[Business processing path] --> D[Authoritative state and ledger]
    C --> O[Committed audit or outbox]
    D --> S[Snapshot scans and reconciliation]
    O --> E[Event-driven evaluation]
    P[External confirmation source] --> R[Effect reconciliation]
    D --> R
    S --> F[Findings with evidence]
    E --> F
    R --> F
    H[Freshness and coverage monitoring] --> F
```

| Observation method | Advantages | Limitations to understand |
| --- | --- | --- |
| Observing near processing path | Has action and decision context | Can share faults with app or lose data if emitted non-durably |
| Event-driven evaluation | Fast detection and transition tracking | Must handle duplicates, lag, out-of-order, and lost events |
| Scanning data stores | Sees stored state; catches write paths emitting no events | Has latency, cost, and read-consistency requirements |
| External reconciliation | Verifies effects outside the application | Depends on lag, scope, and completeness of external feeds |

An event built in memory and sent before commit can describe a change later rolled back. An event sent post-commit via a non-durable step can vanish if the process crashes.

Transactionally coupled audit or outbox records can provide a durable forwarding source by design, yet the consuming pipeline still needs backlog and error monitoring.

No single location sees every truth. Document each monitor's observation limits instead of simply claiming "monitoring is enabled."

## 6. Reading data at a consistent boundary

Suppose a transaction settles a successful refund:

```text
Before: F = 0, R = 600,000.
After:  F = 600,000, R = 0.
```

If a monitor reads `F` after the transaction but reads `R` from a lagged source still holding the old value, it can erroneously sum 1,200,000. That data is stitched across two points in time, not evidence that the authoritative balance violated the rule.

### 6.1. Within the same database

Comparisons require snapshots matching the database engine's guarantees and query structure. A transaction merely marked "read only" does not prove multiple queries see the same snapshot.

Use a single consistent query or appropriate isolation level and snapshot mechanism. Understand real behavior instead of inferring from annotation names.

For paginated scans, determine at what time each object is evaluated. Do not sum pages read at different times into a global total and interpret it as a single snapshot.

### 6.2. Multiple sources or services

Two sources can update with different latencies. Know the processing position, version, or data watermark each source has covered.

Matching-looking timestamps do not create a distributed snapshot. Clocks can skew, and recording time can differ from business time.

If data is insufficient for the same decision or reconciliation scope, report pending or insufficient evidence per contract.

### 6.3. Do not use current values to judge historical decisions invalid

An approver losing permissions today does not retroactively make yesterday's valid decision invalid. Conversely, a policy requiring current permissions at execution time must be checked at that boundary.

Monitors must use the policy version and data meaningful at the relevant decision. Retain readable snapshots or references rather than only a final status flag.

## 7. SQL examples: checking balances and reconciling detail ledgers

The queries below illustrate concepts. They assume authoritative data, consistent integer minor units for money, and reads meeting the system's snapshot requirements.

### 7.1. Finding direct balance violations

```sql
SELECT tenant_id,
       payment_id,
       currency,
       captured_minor,
       refunded_minor,
       reserved_minor
FROM payment_refund_balance
WHERE captured_minor < 0
   OR refunded_minor < 0
   OR reserved_minor < 0
   OR refunded_minor > captured_minor
   OR reserved_minor > captured_minor - refunded_minor;
```

In this simple model, `captured_minor` represents the refund limit. Columns are assumed non-nullable; if the schema allows nulls, monitor missing values separately rather than letting `NULL` comparison semantics mask issues.

Returned rows indicate observed records violating the predicate. They do not automatically identify the actor, root cause, or money actually sent externally.

### 7.2. Reconciling counters against canonical operations

Assume each operation has one canonical record with current status, positive amount, and explicit currency. Do not use raw message deliveries as the operation ledger since they may repeat.

```sql
WITH operation_totals AS (
    SELECT tenant_id,
           payment_id,
           currency,
           SUM(CASE
                 WHEN state = 'SUCCEEDED' THEN amount_minor
                 ELSE 0
               END) AS expected_refunded,
           SUM(CASE
                 WHEN state IN ('RESERVED', 'SUBMITTING', 'UNKNOWN')
                 THEN amount_minor
                 ELSE 0
               END) AS expected_reserved
    FROM refund_operation
    GROUP BY tenant_id, payment_id, currency
)
SELECT b.tenant_id,
       b.payment_id,
       b.currency,
       b.refunded_minor,
       b.reserved_minor,
       COALESCE(o.expected_refunded, 0) AS expected_refunded,
       COALESCE(o.expected_reserved, 0) AS expected_reserved
FROM payment_refund_balance b
LEFT JOIN operation_totals o
  ON o.tenant_id = b.tenant_id
 AND o.payment_id = b.payment_id
 AND o.currency = b.currency
WHERE b.refunded_minor <> COALESCE(o.expected_refunded, 0)
   OR b.reserved_minor <> COALESCE(o.expected_reserved, 0);
```

Aggregating operations before joining avoids multiplying amounts when joining tables with multiple related rows. Tenant and currency scope must be preserved in both `GROUP BY` and `JOIN`.

`COALESCE` to 0 is meaningful only when the operation source is known to be complete and missing rows genuinely mean zero amount. If data is unsynced or archived elsewhere without including baseline balances in reconciliation, do not default missing parts to 0.

### 7.3. What these queries do not cover

Queries starting from the balance table will not automatically detect orphaned operations lacking a corresponding balance row. Add reverse-direction checks, uniqueness checks, unknown-status checks, and referential checks.

If old operations are archived or rolled up, reconciliation must include baseline figures plus remaining rows accurately. Do not scan a slice of history and compare it against lifetime counters.

Summation data types must be large enough. If summation overflows, a query errors, or a partition is skipped, that evaluation run must not be recorded as passing.

## 8. Event-based monitoring: duplicates, lag, and out-of-order delivery

An event-consuming monitor can check:

- Whether prior state permitted the transition.
- Whether the decision references the right object and content.
- Whether an obligation recorded extra effects.
- Whether sensitive changes lack contractually required events.

Identify events with stable IDs. The same event delivered twice is not two refunds.

### 8.1. Operation identity differs from event identity

An operation can emit multiple events such as reserved, submitted to provider, and confirmed succeeded. Do not collapse them into one merely because they share an `operationId`.

Conversely, an event forwarded multiple times should retain identity so the monitor does not double-count effects.

### 8.2. Ordering must rely on source semantics

Aggregate version, sequence number, or source stream offset can reconstruct order within the corresponding scope. Do not rely solely on receipt timestamp.

If one version emits multiple events, storing only "seen version 13" and dropping all subsequent version-13 events can lose valid data. Deduplication must match true identity and ordering semantics.

Version gaps must be interpreted per source contract. Not every version number necessarily corresponds to an event type the monitor subscribes to.

### 8.3. State retention and replay

If the monitor remembers completed operations or processed events, retain state for at least the window over which redeliveries can arrive.

Expiring deduplication state too early can cause old events to be counted again. Replaying to rebuild monitor state should also avoid generating fresh alert waves for the same open issue when nothing meaningful changed.

## 9. Classifying outcomes: pass, violation, and insufficient data

A monitor should represent multiple states rather than just a boolean.

| Outcome | Meaning |
| --- | --- |
| `PASS` | Predicate satisfied across evaluated scope and sufficient data |
| `VIOLATION` | Sufficient evidence per contract that predicate was broken |
| `PENDING` | Awaiting data or valid processing steps within defined window |
| `UNKNOWN` | Insufficient data, source failure, or cannot evaluate reliably |
| `NOT_APPLICABLE` | Object excluded from rule for a defined reason |

These names are illustrative. Teams may pick other names while preserving semantic distinctions.

### 9.1. Wait windows must be justified

An async projection may need time to catch up. Use wait windows grounded in data contracts and detection goals, paired with tracking limits.

Do not add an arbitrary long wait to make alerts disappear for an invariant that must hold immediately at the authoritative source. If the authoritative balance already shows overcommitment in a consistent snapshot, dashboard lag does not explain that violation away.

### 9.2. Timing out does not always confirm a business violation

If an outcome event has not arrived past the deadline, what is known may be a slow pipeline or an unknown operation. Distinguish this from proof that money was refunded over the limit.

Raise alerts for staleness, missing data, or timing-contract breaches and escalate. Never fill in an unobserved business outcome yourself.

### 9.3. Zero findings is not a pass

A scan processing 0 objects because the source failed must not report "0 violations" as a successful full check.

A `PASS` result must bind to the read scope, data checkpoint, monitor version, and evaluation timestamp. It does not prove every object at every time is safe.

## 10. Monitoring the pipeline itself and its coverage

Monitors can also stall, drop partitions, fail to parse new schemas, or lose access. Observe the monitoring mechanism itself.

Useful telemetry:

- Last successful evaluation timestamp.
- Processed source offset and lag per partition or scope.
- Eligible object count versus actually evaluated object count at the checkpoint.
- Count of `UNKNOWN` outcomes, read errors, and computation errors.
- Count of unparseable or dead-lettered events.
- Age of unresolved re-evaluations.
- Alert delivery health and responder reachability.

A coverage ratio needs a meaningful denominator. Total repeated checks is not the number of distinct objects covered. Checking one payment 1,000 times does not substitute for leaving 999 others unchecked.

### 10.1. Freshness is not just an average

Low average lag can hide one stalled partition. Monitor lagging scopes and maximum meaningful data age under the contract.

If the source provides no completeness watermark, know that limitation. Do not label data "complete up to time T" merely because the monitor saw one event timestamped T.

### 10.2. Clocks and observation time

Differences between producer-sent time and receipt time can suffer clock skew. Distinguish source-measured lag from processing time measured inside one component.

When detection SLAs are tight, define which clock is trusted and how clock sync is verified. Negative or spiking lag charts can reflect measurement issues rather than business data traveling backward in time.

## 11. Designing actionable findings and alerts

A finding must carry enough evidence to verify without forcing on-call responders to infer from an aggregate number.

Example:

```json
{
  "findingId": "finding-refund-2048-episode-3",
  "invariantId": "REFUND_NO_OVERCOMMIT",
  "evaluationId": "evaluation-8841",
  "monitorVersion": "2",
  "result": "VIOLATION",
  "observedAt": "2026-11-21T04:25:16Z",
  "scope": {
    "tenantId": "organization-a",
    "paymentId": "payment-2048",
    "currency": "VND"
  },
  "evidence": {
    "limitMinor": 1000000,
    "refundedMinor": 600000,
    "reservedMinor": 500000,
    "excessCommittedMinor": 100000,
    "balanceVersion": 53
  },
  "source": {
    "kind": "AUTHORITATIVE_BALANCE_SNAPSHOT",
    "completeForEvaluation": true
  },
  "status": "OPEN"
}
```

This example confirms overcommitment at the balance source without asserting 100,000 VND was actually over-refunded externally. Reconcile reservations and provider records to establish real effects.

Snapshot checkpoints or evidence references must carry real meaning in the system. Do not set a `complete` field by intuition and use it to validate conclusions.

### 11.1. Deduplicating alerts per violation episode

Repeated scans seeing the same violation can update an open finding: first/last seen timestamps, observation count, and latest evidence.

Grouping keys must reflect the invariant and appropriate scope, optionally adding an episode identifier. Do not collapse all payments of an organization into one finding if doing so obscures which objects need remediation.

Acknowledging an alert differs from resolving a violation. Close findings only upon verified conditions: source advanced to a valid checkpoint, re-evaluation passed, or an approved remediation decision was recorded.

### 11.2. Keep metric label cardinality bounded

Aggregate metrics can include dimensions like invariant, outcome, service, and environment. Putting every `paymentId`, `operationId`, or user into metric labels creates excessive time-series cardinality and resource exhaustion.

Per-object details belong in findings, logs, or protected query stores. If splitting metrics per organization is needed, set explicit cardinality bounds and purpose.

Names like `evaluation_total`, `violation_total`, and `last_successful_evaluation_at` work as illustrations. Distinguish evaluation count, violating object count, and open finding count; they are not the same quantity.

## 12. Triaging severity and investigating

Do not treat every signal identically:

| Signal | Initial verification direction |
| --- | --- |
| Arithmetic violation on consistent authoritative source | Inspect operations, commitments, and write paths |
| Drift between balance and operation ledger | Inspect transactions, duplicate settlements, missing data, and archival |
| Drift against provider | Inspect unknown states, links, and reconciliation scope |
| Surge in rejections | Check buggy clients, product changes, and abuse signs |
| Monitor missing data or stalled progress | Check pipeline, sources, schemas, and coverage |
| Long-lived reservations | Check workers, provider, and timing policy; do not auto-release |

An investigation workflow can follow:

1. Identify invariant, organization, object, version, and source checkpoint.
2. Verify data is sufficient and consistent to conclude.
3. Distinguish genuine violation from valid pending work or monitor misconfiguration.
4. Trace related operations, requests, jobs, decisions, and audits.
5. Reconcile external effects if assets left the local system.
6. Apply scoped containment per defined authority and workflow.
7. Re-evaluate after remediation and preserve root-cause evidence.

If further refunds on a suspect payment must be blocked, route that action through an authorized, narrowly scoped, audited command. Do not give monitors permission to overwrite counters just to clear alerts.

Likewise, never release reservations or reset totals based on a lagged source. Modifying data is a sensitive business action requiring independent evidence and coordination.

## 13. Testing monitors with both violations and missing evidence

Test suites should include valid states that look tricky to distinguish from bugs, rather than only one negative-number sample.

| Scenario | Expected test result |
| --- | --- |
| Authoritative balance and ledger match within limits | `PASS` for exact scope and data checkpoint |
| `F + R > P` at authoritative snapshot | `VIOLATION` with exact values and object |
| Negative balance or missing required data | Data error detected per matching rule |
| `F` and `R` shifted atomically | No false alert from monitor stitching two timestamps |
| Projection lagged within deadline | `PENDING` per contract; does not claim monetary violation |
| Source unreachable | `UNKNOWN` or evaluation error; does not report pass |
| Duplicate event delivery | Does not double-count totals or findings |
| Out-of-order events | Recovers or waits per rule; does not conclude solely from arrival order |
| Missing partition or data range | Coverage and freshness reflect the gap |
| Operation without matching balance | Reverse check detects orphan record |
| Archived historical data | Reconciliation includes proper baseline balance; does not default missing to 0 |
| Multi-row join multiplying amounts | Summation does not create phantom violations |
| Sum overflows data type | Reports evaluation error; never silently skips |
| Monitor stops and replays | Neither drops needed state nor raises meaningless new alerts |
| Policy changes | Historical decisions evaluated under applicable policy |
| Alert sender fails | Signals forwarding failure and provides continuation mechanism |

Use test data and fault injection in environments designed for testing. You do not need to trigger a real bad refund to prove a detector recognizes violating datasets.

Unit tests suit predicates and evaluation states. Integration tests are needed for snapshots, queries, aggregations, event sources, and finding persistence. Testing the alert delivery path verifies detections actually reach responders.

A useful end-to-end test sends a clearly tagged test event or object through the pipeline and verifies the monitor evaluates it within the deadline. That proves the observation path works for that case, without proving coverage of all production data.

## 14. Rolling out and evolving monitors safely

A new monitor can misinterpret statuses, miss baseline data, or apply the wrong policy version. Run it in shadow/log-only mode to cross-check before wiring it to urgent pages or automated responses.

Specify:

- Target object scope and applicable policy versions.
- Baseline dataset or historical backfill required.
- Late-arriving data handling.
- Thresholds for timing conditions and operational signals.
- Evidence storage location and access control.
- Query cost, source impact, and run schedule.
- How monitor versions change and findings are re-evaluated.

Do not use percentage thresholds to water down an absolute invariant without changing its definition. You can tune notification urgency by scope and impact, yet a confirmed violation remains a violation.

Heavy scans can contend with operational workloads. You can batch, use appropriate read sources, or use forwarded streams, while explicitly documenting effects on freshness, completeness, and detection capability.

When schemas change or new statuses are added, update monitors accordingly. Unknown statuses should raise an actionable signal rather than being silently excluded from sums.

## 15. How to design a practical monitoring contract

For each critical invariant, follow this sequence:

1. State the predicate, scope, and timing when it must hold.
2. Select authoritative sources for state, decisions, and effects.
3. Define sufficient data to conclude along with consistency boundaries.
4. Choose event-driven evaluation, scans, reconciliation, or a combination.
5. Define `PASS`, `VIOLATION`, `PENDING`, and `UNKNOWN`.
6. Handle duplicates, lag, out-of-order delivery, historical archival, and policy changes.
7. Measure freshness, coverage, and health of the pipeline itself.
8. Design findings with evidence, deduplication, and triage paths.
9. Test violations, missing data, and tricky valid states.
10. Keep automated reactions within authorized, verifiable scopes.

A concrete contract might read:

> The refund monitor evaluates balances and the operation ledger per organization, payment, and currency on sufficient data. Limit violations at the authoritative source create findings with evidence. Lag or missing data is represented separately and never counted as passing. Repeated observations of the same issue are linked, and any subsequent repair or block runs through authorized business commands.

Invariant monitoring creates value when conclusions carry scope, data checkpoints, and trustworthy evidence. It helps uncover broken rules, uncovered execution paths, and moments when the system lacks enough information to assert safety.
