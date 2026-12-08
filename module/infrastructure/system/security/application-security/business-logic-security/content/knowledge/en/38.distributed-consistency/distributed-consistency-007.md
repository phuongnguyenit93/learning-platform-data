# Consistency monitoring: monitoring consistency of distributed business workflows

## 1. What should be monitored when every service reports success?

An order may pass through Order Service, Payment Service, Inventory Service, and Shipping Service. Each service has its own data, transactions, and update timing. All components being healthy does not mean the overall workflow upholds business rules.

For example, the payment service already refunded an order cancelled before shipment, yet a stale shipping worker still issues a dispatch command. Or the same refund operation posts two ledger entries even though every HTTP call returned success.

**Consistency monitoring is the practice of observing business state and evidence across relevant places, comparing them against defined rules, and detecting and tracking discrepancies until resolved.** It must answer which objects are affected, which rules are unsatisfied, whether observations are sufficiently fresh, and which obligations remain unfinished.

In Business Logic Security, this activity helps surface the aftermath of duplicate requests, unauthorized operations, bypassed approvals, price tampering, or broken state-machine transitions. A consistency alert alone does not prove an attack; rather, it points to where side effects and decision chains need inspection.

Monitoring belongs to the detection and recovery layer. Transactions, data constraints, idempotency, and object-level authorization must still prevent violations right at the write path. Never permit over-limit refunds and treat a subsequent alert as equivalent protection.

## 2. Running scenario: an order being cancelled

Suppose order `ord_88` has a finalized value of 600,000 VND and has been captured. The customer requests cancellation before goods ship. The workflow must confirm stopping shipment, handle the reservation, and refund per policy.

Relevant data may live across the following sources:

| Service or source | Authoritative data in this example |
|---|---|
| Order Service | Order, cancellation acceptance decision, cancellation plan version |
| Payment Service | Captures, refunds, held budget shares, and transaction links |
| Ledger | Monetary effects recorded per the internal model |
| Inventory Service | Reservations, amounts still held, released, or consumed |
| Shipping Service | Status and evidence of shipment creation, cancellation, and dispatch |
| Inbox/outbox | Events durably recorded, accepted, or applied per contract |
| External providers | External processing outcomes queried or reconciled per protocol |

Authoritative sources must be identified per data category. A copy of payment status inside Order Service is a projection; it does not substitute for payment records or evidence from the refund executor.

A `PAID` field on the order alongside a completed refund is not enough to conclude an error. That may be a lagging projection, or `PAID` may record historical payment per the product model. Monitoring rules must rest on exact state semantics, not merely comparing field names across services.

## 3. Turning invariants into observable rules

A monitoring rule should state applicability conditions, required data, allowed timing, and violation evidence.

### 3.1. Safety rules

These are conditions that must never be false at protected effect points, such as:

```text
Total succeeded refunds + budget held for unresolved refunds
    <= refundable amount of the same payment.

An approved refund request
    has no more than one successful execution.

A reservation cannot be both released as unused
    and consumed for the same shipped inventory.

No new shipment command is created against an active cancellation decision
    per the shipping step's protocol.
```

Monetary totals must share the same payment, currency, and status classification. Do not sum completed refunds with a planned record that created no effect and falsely alert on over-refunding. Nor ignore held amounts when evaluating remaining spendable budget.

Monitoring must never grant a "permitted violation window" for monetary invariants just because the system uses eventual consistency. When evidence is insufficient to assert totals, mark data incomplete instead of concluding safe or alerting via wrong addition.

### 3.2. Liveness and convergence rules

These are obligations that must finish within a defined time frame, such as:

- A durably accepted cancellation request must reach an outcome or managed exception state.
- A mandatory event for a projection must be applied within the target window.
- A refund in an undetermined state must be queried or reconciled, not forgotten.
- A reservation no longer permitted to stay held must be released through the proper flow.

A learning example might set targets of two minutes for projection updates and fifteen minutes for resolving refund steps. Those numbers are hypothetical for study; real systems require targets derived from business contracts and integration mechanics.

Missing a time target is an event requiring attention, yet does not by itself prove an external effect failed. An overdue refund may still be processing at the provider.

### 3.3. Sample rule definition

```text
rule_id: REFUND_REQUEST_EXECUTED_ONCE
applies_to: refund requests with at least one successful execution
scope: tenant + approved_refund_request_id
evidence: successful refund records and authoritative ledger links
condition: count of successful executions <= 1
time_policy: safety invariant, zero window permitting duplicate execution
on_incomplete_evidence: mark insufficient data, do not conclude satisfied
response: open discrepancy case and inspect impact scope
```

This sample illustrates specification structure, not a mandatory configuration format for any specific tool.

## 4. Distinguishing acceptable lag from confirmed violations

Suppose Payment Service recorded a successful refund while Order Service has not yet applied the result event. If the business allows replicas to update after lag, this may be a converging state.

Conversely, if the ledger shows two wallet credits for the same single authorized execution, projection lag cannot explain creating a monetary side effect twice.

| Classification | Meaning | Appropriate action |
|---|---|---|
| `CONSISTENT` | Sufficient evidence and rule holds within observed scope | Record check outcome and keep monitoring |
| `PENDING_CONVERGENCE` | A step has not converged yet, still within contractually allowed window | Track age and progress; do not autonomously re-execute business logic |
| `CONFIRMED_VIOLATION` | Sufficient evidence shows the rule was violated | Alert by impact severity and open remediation workflow |
| `OBSERVATION_INCOMPLETE` | Source missing, data too stale, incomplete scan, or misaligned observation boundary | Restore observability; preserve unknown status |
| `NEEDS_REVIEW` | Conflicting data or exceptions unsafe to auto-classify | Preserve evidence and route to business review |

These names are illustrative. The critical point is that a failed query must never become "no refunds exist" or "everything is consistent." Absent data differs from absent effects.

A discrepancy awaiting convergence must escalate once it exceeds targets or receives new evidence. Never stretch the window endlessly by resetting start time to the latest poll timestamp.

## 5. Matching the exact operation and version

### 5.1. Linking identifiers

A correlated dataset may include:

```text
tenant_id
order_id
workflow_id
cancellation_plan_id
payment_id
refund_request_id
refund_operation_id
reservation_id
shipment_operation_id
event_id
```

IDs serve distinct responsibilities. Event IDs track event delivery; operation IDs identify logical effects; attempt IDs track individual attempts. Two different event IDs can still request the exact same refund.

Never join records solely by customer name, amount, or nearby timestamps. Two legitimate transactions can share an amount; two tenants can share a short order code. Scope and linkage must derive from trusted workflow data.

### 5.2. Versions of the same object

If Order Service moved a cancellation plan from version 17 to 18, a consumer holding version 17 may be lagging. However, never compare payment version against order version as if they shared a global sequence.

Versions or sequences hold meaning only within defined scopes and contracts. If a projection subscribes only to certain event types, missing a sequence number may not mean a lost message. To detect gaps, you must know which sequence is guaranteed contiguous for that projection.

### 5.3. Apply evidence differs from delivery evidence

A broker ACK, consumer receipt, or "started processing" log does not necessarily prove the business effect committed.

Under proper design, inbox applied state should be written in the same transaction as local effects. If checkpoints are saved before effects, monitoring that checks only checkpoints may report convergence while business data is missing.

To conclude an obligation is fulfilled, verify corresponding state and effect data—not merely message counts passing through a queue.

## 6. Consistency of observation data itself

A monitor might read payment at 10:00:00, order at 10:00:05, and ledger from a replica lagging at 09:59:30. Those results do not form a global snapshot merely because they were collected in the same loop.

### 6.1. Store freshness and source for every piece of evidence

Each observation should capture metadata such as:

```text
source
entity_id
source_version or appropriate progress watermark
observed_at
source_recorded_at if meaningful per contract
read_freshness/completeness
evidence_reference
```

Distinguish event occurrence time, source recording time, and monitor observation time. Clocks across systems skew; never sort all state transitions solely by timestamp and treat that as guaranteed causal order.

### 6.2. Do not assume a global snapshot exists

Correlate around a specific operation using immutable data like receipts and ledger entries alongside committed versions or applied watermarks. If sources do not yet form a consistent picture, the monitor can perform bounded re-reads or wait for additional evidence.

A progress watermark proves only what its contract actually guarantees. "Polled up to now" does not prove all late-arriving records were seen. "Read sequence 100" also does not prove all prior effects committed unless the protocol gives that guarantee.

Never lock all databases just to make a global check convenient. Monitors need an evidence model suited to distributed boundaries and operational load.

### 6.3. Interpret negative results cautiously

Not seeing a refund in a lagged replica does not prove the provider has not refunded. Not seeing an operation while the original transaction may still be running also does not permit issuing a new command.

Missing or overly stale sources must reflect in conclusion confidence. For critical rules, require authoritative data and clear sufficiency conditions before triggering automated repair.

## 7. Multi-layered monitoring architecture complementing itself

```mermaid
flowchart LR
    A[Write-path transactions and constraints] --> B[Ledger, state, inbox, and outbox]
    B --> C[Event-driven checks]
    B --> D[Periodic reconciliation]
    C --> E[Evaluate rules and evidence completeness]
    D --> E
    E --> F[Discrepancy cases and alerts]
    F --> G[Investigation or controlled recovery commands]
    G --> A
    E --> H[Track convergence and open obligations]
```

### 7.1. Event-driven checks

An event like `RefundSucceeded` can trigger correlation of the operation, ledger, and cancellation workflow. This enables fast detection, though events can be dropped on the observation path, duplicated, or reordered. The monitor itself must process idempotently and consult source data when confirmation is needed.

### 7.2. Periodic reconciliation

Scheduled jobs find unfinished obligations, reconcile totals, and re-verify data after recovery. They catch cases missed by event paths or jobs sitting idle too long.

Periodic scans require explicit coverage scope, stable pagination, and checkpoints. For mutable or late-arriving data, use overlapping scans, lookback windows, or supplementary reconciliation. Never let advancing cursors permanently skip updates appearing later on older objects.

### 7.3. Sampling and full coverage

Sampling reduces cost and spots trends, yet does not prove every payment or order is consistent. Invariants requiring full coverage need corresponding verification mechanisms or evidence.

Scale checks according to risk and load: partition work, rate-limit queries, and avoid turning the monitor into a source of lock contention or overload for a struggling service.

## 8. Flow for evaluating a cancellation workflow

The snippet below is pseudocode, not a standard API or runnable Java code:

```text
candidate = readDurableWorkflowCandidate(tenant, workflowId)
ruleSet = loadApplicableRuleVersion(candidate.policyVersion)

evidence = collectAuthorizedEvidence(
    candidate.orderId,
    candidate.cancellationPlanId,
    candidate.linkedOperations
)

if evidence is unavailable, too stale or incomplete for the rule:
    recordObservationIncomplete(candidate, evidence)
    preserveExistingOpenIssues()
    return

if evidence belongs to incompatible plan versions or observation boundaries:
    requestBoundedRefreshOrClassifyForReview(candidate, evidence)
    return

findings = evaluateBusinessRules(ruleSet, evidence)

for finding in findings:
    caseKey = stableCaseIdentity(
        finding.ruleId,
        tenant,
        finding.businessOperationId,
        finding.violationKind
    )

    if finding is a confirmed safety violation:
        upsertOpenCaseWithoutResettingOriginalAge(caseKey, finding.evidence)
        routeAccordingToImpactAndPolicy(caseKey)

    else if finding is permitted convergence still within target:
        trackOutstandingObligation(caseKey, originalStartTime)

    else if finding exceeds its progress target:
        openOrUpdateOverdueCase(caseKey, finding.evidence)

resolvePreviouslyOpenCaseOnlyWithSufficientNewEvidence()
```

Each rule must have its own evidence preconditions. Local data alone may suffice to confirm a refund executed twice even when shipping status is unreadable. Do not delay all conclusions merely because an unrelated source is missing; equally, never evaluate a rule needing that source using incomplete data.

Monitors should retain the data references and versions that produced each conclusion. A generic "order in wrong state" alert lacking rule ID, scope, or evidence is hard to investigate and invites mis-repair.

## 9. Alerts must tie to impact and handling lifecycles

### 9.1. Avoid creating a new alert on every poll

Use a stable identity keyed by rule, tenant, and affected object or operation. Update the existing case when new evidence arrives rather than generating thousands of duplicates obscuring a single discrepancy.

Preserve both obligation start time and first detection time. Those two timestamps may differ. Monitor restarts or redelivered events must never reset the age of a pending refund.

### 9.2. Severity levels aligned to business meaning

Brief projection lag differs from double-crediting a wallet. Weigh invariant nature, object count, monetary amounts per currency, potential for further side effects, and evidence certainty.

Never add amounts across multiple currencies into one "risk" number without a defined conversion rule. Never double-count the same monetary amount just because it violates several related rules.

### 9.3. Acknowledging an alert does not mean it is fixed

A lifecycle may include `OPEN`, `ACKNOWLEDGED`, `INVESTIGATING`, `MITIGATED`, and `RESOLVED`. Names vary by system; distinguish someone claiming ownership from evidence that the invariant is restored or the obligation is settled.

Never close an alert because the next poll errored, a source became unreachable, or data disappeared from a projection. An unobservable status may be needed, yet the prior issue remains open until resolved with proper evidence.

Flapping suppression can help with convergence lag, yet must never hide a confirmed duplicate monetary effect. Rule version updates should also retain explanation history rather than silently vanishing open cases.

## 10. Controlled recovery, never arbitrary data edits

A monitoring finding is input to a handling decision, not automatic permission to write across every system.

| Finding | Potentially appropriate handling direction |
|---|---|
| Outbox written but not yet published | Resume work via outbox path using the same identity |
| Consumer accepted but not yet applied | Recover processing via deduplicated handler with state checks |
| External refund outcome unknown | Query or reconcile using stable operation |
| Reservation appears held too long | Re-evaluate release conditions at Inventory Service then run permitted command |
| Two monetary effects for same request | Contain blast radius, block further invalid effects, and process audited adjustment |
| Shipping command arrived late after cancel | Check real status and handle via matching shipping/cancellation workflow |

Before executing a repair effect, the authoritative service must re-read current state and verify permissions, versions, budgets, and business preconditions. An alert snapshot may already be stale by the time the repair command arrives.

Recovery actions need stable identities and dedicated deduplication. Two monitors or two operators handling one case must never issue two refunds. Recovery outcomes themselves must also be monitored and reconciled.

Never force a counter to a desired number without explaining ledger discrepancies. Never blindly replay all events, issue a new refund after timeout, or increment stock for goods physically shipped. Those shortcuts can introduce additional business logic flaws.

If subsequent steps must be blocked to limit damage, enforcement must happen at the authoritative service with explicit scope, preconditions, and permissions. A flag inside the monitor does not automatically halt workers running in other services.

## 11. Protecting the monitoring system itself

Because monitors see data across services, read privileges must be restricted by purpose, tenant scope, and sensitivity. Evidence should carry access-controlled references rather than copying entire payment payloads into alerts.

A service account reading and evaluating rules does not inherently need permission to issue refunds or edit balances. If automated recovery exists, use appropriate identities and command paths with object limits and audits for those actions.

Never let users send a "discrepancy detected" message to arbitrarily trigger refunds or account locks. Observation sources must be authenticated; contents must still be cross-checked against authoritative business data before producing effects.

Status information and investigation cases also carry object-level authorization. Knowing an order ID or operation ID does not permit users of another tenant to view amounts, beneficiaries, or internal evidence.

In security analysis, discrepancies can be correlated with price-change history, approvals, actors, duplicate requests, or denied accesses. Correlations assist investigations; never conclude an actor has malicious intent solely because two events occurred close in time.

## 12. Monitoring observability and coverage

A healthy-looking monitor that cannot read Payment Service creates a false sense of security. Track the health of the checking process itself:

- Latest full scan per partition or scope.
- Data staleness per source and count of rules with insufficient evidence.
- Count of objects awaiting check alongside backlog age.
- Source access errors, rate limits, and checkpoint progress.
- Elapsed time from obligation creation to sufficiently evidenced conclusion.

Heartbeats prove only that the process is alive, not that every partition was scanned or every rule evaluated. Likewise, one successful poll does not replace full-scope reconciliation completion milestones.

Restarts, backup restores, or source switches can lose checkpoints or disrupt observed version continuity. Preserve source and run metadata to detect data regressions, re-scans, and deduplicate check results.

Metrics should use bounded-cardinality labels such as rule group and outcome type. Order IDs, keys, and operation IDs belong in detailed case records or protected logs, not unbounded metric labels.

## 13. Testing rules, observations, and response workflows

Tests must include missing data and normal lag, not only definitively broken states. Otherwise, monitors may flood false alerts or trigger dangerous automated repairs.

| Scenario | What to verify |
|---|---|
| Refund succeeded, projection still within allowed update window | Classified as awaiting convergence per rule; no extra refund |
| Projection exceeds target without progress | Overdue case preserves exact age and evidence |
| Two successful refunds for a single-execution-only request | Violation detected even with different event IDs |
| Same event received multiple times | Totals and alert cases are not duplicated |
| In-flight refund holding budget yet incomplete | Budget sum accounts accurately for status; neither missed nor double-counted |
| Payment source unreachable | Does not treat empty set as zero refunds |
| Replica or ledger data lagging | Does not assert cross-source discrepancy when evidence is misaligned |
| Read two different cancellation plan versions | Bounded re-read or classified as needing review |
| Out-of-order events or non-global sequences | Does not infer ordering beyond source contract |
| Broker ACKed yet effect uncommitted | Does not conclude obligation finished solely from ACK |
| Multiple tenants share short order codes | No cross-tenant data joining or evidence leakage |
| Two transactions with same amount and close timestamps | Not mistakenly merged into the same effect |
| Monitor restarts or re-receives candidate | Issue age and case identity do not reset |
| Open alert followed by source data error | Does not automatically mark itself resolved |
| Two processes request recovery concurrently | Recovery effect created only once per shared identity and invariants |
| Worker alters state after monitor read | Repair path re-checks preconditions; never blindly applies stale snapshot |
| Cursor scan hits late-arriving data or old object updates | Lookback/reconciliation avoids permanently skipping items |
| One partition unscanned despite process heartbeat | Missing coverage detected |
| Monetary data in multiple currencies | Not summed together or compared with wrong units |
| Rule version changes while case remains open | History and classification rationale preserved without erasing audit trail |

For the order example, verify both conclusion accuracy and subsequent actions: no duplicate refunds, no releasing consumed stock, and no marking complete while unresolved obligations remain.

## 14. Self-check questions

1. Why can cross-system business violations still occur when every service returns success?
2. How do safety invariants differ from convergence time targets?
3. When a data source errors, why must empty values never be used to conclude consistency?
4. Why cannot order versions be compared directly against payment versions?
5. Does a message ACK prove the business effect committed?
6. Before repairing a discrepancy detected from a stale snapshot, what must be re-verified?
7. Why is a heartbeat insufficient to prove a monitor covered every object?

Consistency monitoring brings value by turning distributed data into scoped, evidenced, confidence-rated conclusions, and tracking obligations through resolution. Combined with write-path violation prevention, it helps detect and resolve the consequences of duplicate operations, unauthorized actions, or broken workflows without introducing unintended business side effects.
