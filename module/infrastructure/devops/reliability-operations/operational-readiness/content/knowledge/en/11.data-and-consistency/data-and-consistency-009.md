# Preparing Reconciliation and Auditable Data Correction

When a service suffers an incident, upgrade, failover, or duplicate message processing, data across systems can fall out of sync. An order might be created in the source system without appearing in the read model; a payment provider may settle a transaction while the internal system stays in `PENDING`; a consumer may process a message twice; or a rerun job may credit a balance repeatedly. Restoring connectivity and turning dashboards green does not automatically repair these discrepancies.

Data reconciliation is the process of comparing records or states across relevant systems to detect, classify, and resolve discrepancies. Data correction is the act of restoring data to its valid state per business rules and the authoritative source. Both require controlled preparation, clear accountability, and an audit trail sufficient to explain who changed what, why, based on what evidence, and with what outcome.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, preparing reconciliation and auditable data correction is part of pre-production operational readiness assessment. The module focuses on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; services must prove they can detect missing, duplicate, or inconsistent data, apply repairs through approved procedures, and verify results without introducing further drift. Operational Readiness Review (ORR) must inspect procedures, permissions, test evidence, and audit trails for critical data operations.

## 1. Objectives and Principles

### 1.1. Goals of Reconciliation

Reconciliation must answer four questions:

1. **Which data differs?** Identify missing, duplicate, wrong-value, wrong-state, out-of-order, or unsynchronized records.
2. **Which source holds authority?** Identify the authoritative system or ledger for each business attribute.
3. **What does the discrepancy mean?** Distinguish normal synchronization lag from defects harming users, finances, inventory, or legal obligations.
4. **How do we resolve and prove it?** Select remediation actions, approvers, execution methods, verification, and audit logging.

Reconciliation may run periodically to detect drift, post-incident to restore consistency, post-migration to verify conversion, or on demand via support requests for specific records. Each mode requires fitting scope, deadlines, and control levels.

### 1.2. Mandatory Principles

- **Authoritative source:** define source of truth by domain and attribute—never pick a source merely because it is easy to query.
- **Bounded scope:** constrain systems, timeframes, tenants, record types, and states being reconciled.
- **Pre-fix evidence:** preserve snapshots or diff outputs sufficient to explain the divergence.
- **Pre-execution plan:** specify which records will change, how they will change, and potential consequences.
- **Risk-based approval:** sensitive modifications require independent confirmation from authorized owners.
- **Safe repeatability (idempotency):** rerunning the same repair job produces no unexpected side effects.
- **Pause and resume capability:** process in checkpointed batches, knowing exactly what completed and what remains.
- **Post-fix verification:** verify target state and connected systems—never rely solely on exit codes.
- **Audit trail:** record actor, timestamp, rationale, evidence, approval, outcome, and correlation ID.
- **Data protection:** access only needed fields, mask sensitive data, and restrict read/write permissions.

Never modify data merely to make two tables match. Two systems may use different models, update timings, or consistency levels; a discrepancy might be valid by design. Understand semantics before declaring an error.

## 2. Identifying Authoritative Data Sources

### 2.1. Source of Truth May Vary by Attribute

In distributed systems, a single database is not necessarily authoritative for every field. Examples:

| Attribute | Potential authoritative source | Consuming systems |
|---|---|---|
| Order status | Order service/database | Search index, dashboard, notifications |
| Payment status | Payment ledger or reconciled provider | Order service, accounting, customer portal |
| Account balance | Transaction ledger | Read models, reports |
| Available inventory | Inventory service | Product pages, checkout |
| Customer details | Customer master or identity domain | CRM, analytics, support tools |
| Delivery status | Verified carrier events or logistics service | Order tracking, notifications |

Authoritative sources must be established by domain owners and business rules. A data copy may update faster without holding authority to decide the true value. External providers can serve as evidence for payment transactions, while internal ledger recording still obeys accounting and domain workflows.

### 2.2. Building a Source-of-Truth Matrix

For each critical dataset, document:

- Domain, entity, and attribute names.
- Authoritative source system and owner.
- Related replicas, read models, and consumers.
- Stable reconciliation matching keys.
- Update rules and event ordering.
- Consistency level and tolerable lag.
- Conflict resolution rules.
- Who is authorized to approve data corrections.
- Evidence used for verification.

For example, order service may be authoritative for order status while the payment provider/ledger serves as the reconciliation source for payment outcomes. If the two conflict, never overwrite payment status from a cache value. Query the transaction by provider reference, verify idempotency keys, and apply owner-approved transition rules.

### 2.3. Never Confuse Derived Data with Authoritative Data

Caches, search indexes, materialized views, data warehouses, and dashboards are typically derived data. They can be rebuilt from authoritative sources. When divergence appears, decide whether to patch the copy, rebuild the projection, or fix the source. Editing a read model directly without fixing the underlying event/source risks the divergence reappearing on the next rebuild.

## 3. Defining Reconciliation Scope and Units

A sound procedure explicitly defines what data is compared, over which window, and at what granularity.

### 3.1. Choosing Scope

Scope can be bounded by:

- Environment, region, tenant, or partition.
- Domain/entity and transaction type.
- Start/end time window.
- Current state or transition state.
- Specific outage, migration, deploy, or incident window.
- Set of IDs reported by customers or monitoring.

Prioritize time windows tied to the divergence trigger. If an outage lasted from 10:15 to 11:05, include messages created beforehand but processed afterward, late-arriving events, and transactions with indeterminate outcomes. Never filter solely by target database write time.

### 3.2. Choosing Matching Keys

Prefer stable business keys such as transaction ID, order ID, event ID, payment reference, or defined composite keys. Avoid matching solely on mutable display names, approximate timestamps, or UI strings.

If two systems use different IDs, use a controlled mapping table or join rule. Document cases where one source produces multiple records per entity, one entity generates multiple events, or a transaction splits into parts.

### 3.3. Defining Time Windows and Watermarks

In asynchronous systems, data can arrive late. Define a watermark or grace period before concluding a record is missing. For example, if events normally arrive within 2 minutes but lag up to 15 minutes at peak, running reconciliation after 3 minutes yields false positives.

Specify which timestamp is used:

- Event time: when the event occurred in the domain.
- Ingest time: when the system received the event.
- Commit time: when data was durably persisted.
- Processing time: when the worker processed it.
- Observation time: when reconciliation read the data.

Clocks across systems can drift. When comparing timestamps, understand timezones, clock skew, precision, and field semantics. Never use local-timezone display timestamps as sole keys.

## 4. Classifying Divergence Types

Not all mismatches share the same root cause or remediation. Standardize divergence types for triage and routing.

| Divergence type | Description | Example |
|---|---|---|
| Missing | Record exists in source but missing in target | Payment settled, yet missing from order projection |
| Extra/orphan | Record exists in target without matching source | Read model still holds legitimately deleted entity |
| Duplicate | One entity or side effect appears multiple times | One order generated two shipment records |
| Value mismatch | Same key, differing attribute values | Differing totals or addresses |
| State mismatch | Domain states disagree | Provider captured, yet internal state stays `AUTHORIZED` |
| Ordering/version conflict | Stale event overwrote newer event or version diverged | Projection regressed to an earlier state |
| Aggregate mismatch | Summary disagrees with line details | Ledger total disagrees with sum of transactions |
| Referential mismatch | Invalid cross-entity relationship | Order item references nonexistent order |
| Freshness/lag | Target data has not updated within allowed window | Replica or cache lagging behind |
| Schema/format mismatch | Differing data types, units, or schemas | Timestamps, currencies, or enums converted incorrectly |

### 4.1. Distinguishing Drift from Normal Eventual Consistency

In eventually consistent systems, short lags are expected. Compare age/lag against freshness SLOs or business deadlines. Classify as defects only when bounds are breached, invariants break, or evidence indicates data will not self-converge.

### 4.2. Impact Severity Classification

Reference tiers:

- **Critical:** affects balances, payments, access rights, non-rebuildable data, or many customers; halt affected flows and escalate immediately.
- **High:** affects critical transactions or workflows with duplicate/missing risk; resolve within a short window.
- **Medium:** divergence fixable via replay/rebuild with an accepted workaround.
- **Low:** display or derived-data discrepancies not yet impacting user commitments; schedule normally.

Actual tiers must follow organizational incident and domain policies. Never use record count alone; one erroneous balance record can outweigh thousands of missing telemetry points.

## 5. Designing the Reconciliation Workflow

A reconciliation workflow can be structured into these steps:

```mermaid
flowchart TD
    A[Define scope and source of truth] --> B[Capture consistent snapshots]
    B --> C[Normalize and compare records]
    C --> D[Classify mismatches]
    D --> E{Is correction required?}
    E -->|No: expected lag or valid difference| F[Record and monitor]
    E -->|Yes| G[Prepare correction plan]
    G --> H[Dry run and impact review]
    H --> I{Approved?}
    I -->|No| J[Revise or stop]
    I -->|Yes| K[Execute in bounded batches]
    K --> L[Verify and reconcile again]
    L --> M[Close with audit evidence]
```

### 5.1. Step 1 — Define Purpose and Owners

Record why reconciliation runs: scheduled, post-incident, post-migration, post-replay, or investigation request. Designate business owner, technical executor, data reviewer, and correction approver. For high-risk operations, executors must not self-approve their own plans.

### 5.2. Step 2 — Capture Comparable Snapshots

Read source and target data within a consistent time boundary. If both systems lack a shared snapshot, record read timestamps, watermarks, replication lag, and how mid-run mutations are handled.

Options include:

- Database snapshots or consistent read transactions.
- Exports pinned by watermark or CDC offset.
- Paginated API queries with stable sort keys.
- Immutable event logs or ledgers.
- Checkpoints tracking which partitions/sequences have been read.

Avoid running heavy reconciliation queries against primary databases during peak hours if they impact live traffic. Use suitable replicas, snapshots, or export pipelines, accounting for replication lag so records are not falsely flagged missing.

### 5.3. Step 3 — Normalize Before Comparing

Two systems may represent identical data differently. Before diffing, define normalization for:

- Currency and precision; never compare monetary amounts with floating point when exact decimal precision is required.
- Timestamps, timezones, and granularity.
- Enums, status mappings, and legacy values.
- Nulls, missing fields, empty strings, and defaults.
- Unicode, casing, whitespace, and address formats where normalization is safe.
- ID formats, leading zeros, and composite keys.
- Soft deletes, tombstones, and expired records.

Never normalize in ways that erase business meaning. Rounding currency or stripping timezones can mask real discrepancies.

### 5.4. Step 4 — Compare and Classify

Produce traceable outputs: key, mismatch type, source value reference, target value reference, timestamp/version, and severity. Minimize plaintext sensitive data; use hashes, masked values, or access-controlled record references.

Separate classifications:

- Expected lag: within watermark or freshness SLO.
- Confirmed mismatch: violates invariants or exceeded convergence window.
- Unknown: lacks evidence or confirmed source.
- Excluded: outside scope per approved rules.

Never auto-fix `Unknown` items. Investigate further or route to manual review.

### 5.5. Step 5 — Choose Remediation Actions

Options may include:

- Wait for self-convergence and keep monitoring.
- Replay events or retry jobs with stable IDs.
- Rebuild caches/read models from the source of truth.
- Create missing records via domain APIs or controlled commands.
- Update wrong attributes via version-checked correction commands.
- Post adjusting entries rather than editing/deleting historical ledgers.
- Route records lacking evidence to manual review.
- Leave unchanged and document an accepted exception.

Apply fixes at the right layer. If a read model is wrong while events/source are right, rebuilding the projection is safer than patching rows directly. If a financial ledger is wrong, post a linked adjusting entry rather than mutating recorded history.

## 6. Designing a Correction Plan Before Execution

A correction plan explicitly documents proposed changes so approvers can review impact before authorizing execution.

### 6.1. Mandatory Contents

A correction plan should contain:

| Field | Contents |
|---|---|
| Request ID | Unique correction/reconciliation ID |
| Incident/change reference | Incident, migration, or request triggering the action |
| Scope | Environment, domain, tenant, time range, and record count |
| Source of truth | Authoritative system and owner confirming true values |
| Mismatch set | Keys, divergence types, and severities |
| Proposed action | Specific operation for each record group |
| Expected result | Post-fix state and invariants that must pass |
| Risk/impact | Impact on users, downstream systems, reports, and side effects |
| Preconditions | Conditions required before execution |
| Dry-run result | Projected counts, diffs, and exceptions |
| Execution strategy | Batch size, concurrency, checkpoints, and rate limits |
| Idempotency | How safe re-execution prevents duplicate side effects |
| Stop conditions | Error, mismatch, or impact thresholds triggering halt |
| Rollback/compensation | Recovery plan if outcomes fail or finish partially |
| Approval | Requester, reviewer, and approver |
| Verification | Post-fix queries/tests/reconciliation and pass criteria |

### 6.2. Distinguishing Corrections from Direct Edits

Prefer official domain APIs, commands, or workflows because they enforce validation, authorization, auditing, and required side effects. Direct database edits risk bypassing invariants, event publication, cache invalidation, or ledger rules.

If direct edits are unavoidable due to missing tooling, require justification, reviewed SQL, transaction strategy, exact key filters, expected row counts, backups/snapshots, rollback plans, and approvals. Never run broad updates/deletes with unverified predicates.

### 6.3. Dry Run

Dry runs must report planned changes without writing data. Reports should cover:

- Total records scanned.
- Mismatch counts by type and severity.
- Counts planned for modification, skipping, or manual review.
- Fields/values to change in suitably masked form.
- Projected side effects such as events, notifications, or downstream updates.
- Failed preconditions and unprocessable records.
- Estimated runtime and resource usage.

Dry runs must share the exact selection and transformation logic used in execution mode. If the two code paths diverge, dry-run output does not prove what real execution will do.

## 7. Approval and Separation of Duties

Modification authority must match impact tier. An automated cache repair needs lighter approval than adjusting financial balances or personal records.

| Role | Responsibility |
|---|---|
| Domain/Data Owner | Confirms source of truth, business rules, and expected outcomes |
| Requester | States cause, scope, and remediation objective |
| Data Engineer/Operator | Prepares snapshots, diffs, dry runs, and executes per plan |
| Reviewer | Inspects queries/logic, counts, impact, and rollback plans |
| Approver | Authorizes execution within authority and risk tier |
| Security/Privacy | Confirms access rights and sensitive data handling when needed |
| Service Owner | Accountable for service impact and operational health |
| Auditor/Compliance | Inspects trails and evidence per organizational standards |

Enforce separation of duties for high-impact corrections: preparers must not simultaneously act as final approvers. Approvals tie to a specific correction plan/version; if scope or counts shift materially afterward, re-review is required.

## 8. Safe Execution of Data Corrections

### 8.1. Using Transactions and Version Checks

For single-database transactional updates, use explicit predicates and verify affected row counts. Use optimistic concurrency via version numbers or update timestamps to avoid overwriting concurrent changes made after the dry run.

Illustrative example:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = :order_id
  AND status = 'PENDING_REVIEW'
  AND version = :expected_version;

-- Operator verifies that exactly one row was updated.
-- Otherwise, abort and investigate the changed record.

COMMIT;
```

This merely illustrates optimistic concurrency. Use parameterized queries, check `row count` before committing, and roll back if the count deviates from plan. Never alter statuses arbitrarily; transitions must obey domain rules. In real systems, domain commands are usually safer than raw SQL.

### 8.2. Batching and Checkpointing

For large datasets, split into bounded batches with capped concurrency. Persist checkpoints to track completed batches. Each batch should record:

- Explicit key range or ID list.
- Correction ID and batch ID.
- Expected versus actual record counts.
- Start/end timestamps.
- Status (`PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, or `REVIEW_REQUIRED`).
- Retry count and error summary.
- Next checkpoint cursor.

Avoid offset pagination over mutating datasets, which skips or duplicates records. Prefer keyset pagination, immutable sequences, or snapshot IDs.

### 8.3. Idempotency

Corrections need stable idempotency keys, such as `correction_id + record_id + action_type`. When rerun after timeouts or worker crashes, the system must know whether the step already completed.

For side effects like emitting events, sending notifications, or calling providers, persist step states and use outbox/inbox or deduplication. A database commit followed by failed event publishing must obey the same transactional/messaging guarantees designed for normal traffic.

Never assume a script is safe to rerun merely because SQL contains `WHERE` filters. If the first run succeeded before the operator lost connection, the second run might fail to match or repeat external side effects. Persist durable execution results.

### 8.4. Rate and Load Limiting

Correction jobs compete for CPU, I/O, locks, and connections with live user traffic. Cap batch size, concurrency, transaction duration, and throughput; use replicas/snapshots for reads when suitable. Monitor service SLIs during runs. If latency, errors, or pool waits breach stop conditions, pause immediately.

### 8.5. Never Erase Auditable History

For ledgers, payments, audits, or retention-bound data, avoid updates/deletes that erase history. Post adjustments, reversals, or compensating entries per domain rules. Original records stay intact to explain before-and-after state.

## 9. Audit Trail: Recording Who Changed What and Why

Audit trails must allow an uninvolved reviewer to reconstruct decisions and outcomes.

### 9.1. Minimum Audit Fields

- `audit_event_id`: unique audit event identifier.
- `correction_id` and `batch_id`: links to the plan and execution batch.
- Actor: identity of human operator or service account.
- Approver/reviewer: who confirmed and when approved.
- Timestamp: occurrence time in UTC or agreed time standard.
- Target: entity type, record key, or protected reference.
- Action: create, update, reverse, replay, rebuild, or skip.
- Reason: business justification and incident/change reference.
- Before/after: necessary values or masked diffs/hashes per policy.
- Source of truth / evidence reference: reference verifying the true value.
- Code/config version: version of script, command, or correction logic.
- Result: success, failed, skipped, conflict, or manual review.
- Correlation ID: links logs, traces, workflows, and incidents.
- Approval reference: link to approval covering the exact scope.

### 9.2. Protecting Audit Logs

Audit logs need separated read/write permissions, tamper/delete protections, proper retention, and queryability. For high risk, use append-only or tamper-evident storage with separate backups. Operators executing corrections must not have permission to delete related audit events.

Never log passwords, tokens, private keys, full payment card data, or unnecessary sensitive payloads. Store hashes, masked values, field names, and secure references so authorized personnel can inspect details. Use sound hashing algorithms and canonicalization; hashing does not replace access control since low-entropy values can be guessed.

### 9.3. Recording Unsuccessful Operations

Audits must also record aborted runs, skipped records, rejected approvals, and failed batches. These entries explain why actual counts differ from projections and prevent accidentally rerunning completed portions.

## 10. Rollback, Compensation, and Recovery from Bad Fixes

Not all corrections can roll back by restoring old values. A fix may have emitted events, sent notifications, updated external systems, or been observed by users.

### 10.1. Rollback

Rollback works when changes reside inside an uncommitted transaction or prior state can be restored without clobbering valid later mutations. Always verify versions before rolling back to avoid overwriting newer updates.

### 10.2. Compensation

Compensation executes a new business action to offset prior effects—such as issuing a refund, posting a reversing entry, or emitting a corrective event. Compensation preserves history while documenting how prior effects were remedied.

### 10.3. Forward Fix

For some data, advancing to the correct current state is safer than rolling back. For instance, a projection rebuilt from the authoritative source does not need old snapshots restored. Preserve before/after evidence and document why forward fix was chosen.

### 10.4. Choosing a Strategy

| Situation | Typical suitable strategy |
|---|---|
| Uncommitted transaction with no side effects | Transaction rollback |
| Stale read model/cache while source is accurate | Rebuild or replay projection |
| Wrong transaction recorded in ledger | Domain-compliant adjustment/reversal |
| Message already triggered external side effects | Compensation or forward-fix workflow |
| Some batches finished, others pending | Resume via checkpoint and idempotency |
| Executed state unknown | Reconcile first; never retry blindly |

## 11. Handling Conflicts, Late Events, and Duplicates

### 11.1. Versions and Sequences

When entities carry versions or sequence numbers, use them to catch stale updates. Events with versions older than current state must generally not overwrite newer data unless domain rules dictate otherwise. Specify behavior when versions are missing, duplicated, or gapped.

### 11.2. Out-of-Order Events

If `OrderShipped` arrives before `OrderPaid`, consumers must not guess final state. Park the event, query the source of truth, apply valid transitions, or route to manual review. Reconciliation must distinguish delayed events from lost events.

### 11.3. Duplicates

Deduplicate using event IDs or business transaction IDs. Inspect downstream side effects before replaying. Where idempotency keys are missing, define domain-owner-approved deduplication keys—never treat close timestamps alone as sufficient proof.

### 11.4. Tombstones and Data Deletion

In event-driven systems, tombstones or soft deletes signify intentional deletion. Never restore a record merely because it is missing on one replica. Distinguish business deletions, retention expiry, privacy erasures, and accidental data loss; each follows its own policy.

## 12. Reconciling Financial and Critical Data

Financial data, balances, payments, and inventory demand tighter controls since discrepancies cause direct loss or impact user rights.

Additional principles:

- Use fixed-precision decimals and currency codes; never compare money using floats.
- Reconcile both record counts and total amounts, not summaries alone.
- Use ledgers or authoritative sources designated by domain owners.
- Keep references to original transactions and all adjustments/reversals.
- Separate permissions for creating, approving, and executing corrections.
- Require independent verification for actions exceeding risk thresholds.
- Track reconciliation reports and exception queues to closure.
- Never alter historical ledger rows directly to force totals to balance.

For inventory, account for reservations, releases, shipments, returns, and adjustments. A count difference may reflect active holds rather than corruption. For payments, distinguish authorize, capture, void, refund, chargeback, and settlement; these states are not interchangeable.

## 13. Security and Privacy in Reconciliation

Reconciliation often reads high data volumes across domains. Follow data minimization:

- Read only columns required for comparison.
- Scope queries by tenant, timeframe, and entity.
- Use least-privilege read-only service identities.
- Mask or tokenize personal data in reports.
- Never export production data to personal laptops or unapproved storage.
- Encrypt snapshots/exports and enforce deletion deadlines.
- Control who can download, view, or share diffs.
- Audit data access and correction executions.
- Honor deletion/anonymization policies without resurrecting validly deleted data.

Never paste full before/after records into tickets when IDs and secure references suffice. Reviewers need sufficient proof without seeing out-of-scope sensitive data.

## 14. Operating Periodic Reconciliation

Scheduled reconciliation detects drift before users report it. Cadence depends on criticality, mutation velocity, and processing cost.

Reference schedule:

| Data type | Reconciliation method | Cadence to consider |
|---|---|---|
| Payment/ledger | Transaction-level and aggregate totals | Continuous or multiple times daily |
| Order state | Source vs. projection, overdue pending states | Short intervals or event-driven |
| Inventory | On-hand, reserved, shipped, and adjustments | Business cycles and post-incident |
| Search/read models | Counts, key coverage, version lag | Scheduled or post-rebuild |
| Analytics warehouse | Partition completeness and aggregate checks | After each batch/load |
| Reference/master data | Versions/hashes and record counts | Aligned with change schedule |

These are design examples, not mandatory schedules. Tune frequency to freshness SLOs, domain demands, system capacity, and query cost.

### 14.1. Monitoring the Exception Queue

Every unresolved mismatch needs a status, owner, severity, age, and deadline. Dashboards should show:

- New mismatches by type and severity.
- Total records awaiting resolution.
- Age of the oldest exception.
- Auto-convergence rate on subsequent runs.
- Corrections awaiting approval or in progress.
- Failed batches, retries, and manual reviews.
- Verified corrections versus rolled-back/compensated ones.

Do not monitor new mismatch rates alone. A system can generate few new mismatches while leaving old exceptions unresolved indefinitely.

## 15. Example: Reconciling Payment Status After an Outage

Suppose an ordering service calls a payment provider. During an outage, several requests time out. Some transactions settled at the provider without responses reaching the app; some never reached the provider; and some state-update messages sit queued.

### 15.1. Preparing Reconciliation

1. Define the outage window and affected order/payment IDs with timeouts.
2. Confirm the provider as evidence for external transaction status, and the internal payment ledger as the accounting record per domain rules.
3. Pull snapshots from provider APIs/reports and the internal ledger by transaction reference/idempotency key.
4. Wait past the watermark to avoid flagging late-arriving settlements/events as missing.
5. Compare authorize/capture/refund states, amounts, currencies, and references.
6. Classify transactions as matched, provider-only, internal-only, amount mismatch, or unknown.

### 15.2. Choosing Corrections

| Category | Reference handling |
|---|---|
| Matched | No changes; store reconciliation outcome |
| Provider-only, valid transaction | Use domain command to record result per accounting rules |
| Internal-only, absent at provider | Verify final status and cancel/mark failed per domain rules |
| Amount/currency mismatch | Halt automation; route to Data/Finance Owner review |
| Unknown or provider query error | Keep pending status, retry queries safely |
| Duplicate capture | Escalate and execute reversal/refund per approval |

### 15.3. Execution and Verification

Build a correction plan listing IDs, expected states, source evidence, counts, command logic, and stop conditions. Run dry run, review, and approve. Execute in small batches with idempotency keys tied to the correction ID. After each batch, verify row counts, ledger invariants, event emissions, and workflow states. Re-run reconciliation to confirm mismatches resolved.

If the provider recorded a transaction missing internally, never create a duplicate payment. Use the existing reference to update domain state per rules. If internal records show a transaction absent at the provider, never auto-trigger a new capture without verifying the old request is not still processing slowly; re-query or wait out a safe timeout.

## 16. Sample Correction Plan and Audit Record

### 16.1. Sample Correction Plan YAML

```yaml
correction_plan:
  id: CORR-2026-001
  incident_ref: "[incident or change ID]"
  domain: payment
  environment: production
  scope:
    from: "[UTC timestamp]"
    to: "[UTC timestamp]"
    tenant: "[approved scope]"
    expected_records: 125
  source_of_truth:
    system: payment-provider-ledger
    owner: "[domain owner]"
    evidence_ref: "[secure report reference]"
  mismatch_types:
    - provider_only
  action:
    command: reconcile_payment_result
    idempotency_key: "correction_id + payment_reference"
    batch_size: 10
    max_concurrency: 2
  dry_run:
    completed_at: "[timestamp]"
    records_to_change: 18
    records_skipped: 107
    report_ref: "[dry-run report]"
  controls:
    require_approval: true
    stop_on_unexpected_count: true
    stop_on_invariant_failure: true
    stop_on_sli_degradation: true
  approval:
    requester: "[requester]"
    reviewer: "[reviewer]"
    approver: null
    approved_at: null
  execution:
    status: NOT_STARTED
    checkpoint: null
  verification:
    reconciliation_ref: null
    status: PENDING
```

These sample values illustrate structure only. Scope, counts, commands, batch sizes, and concurrency must be set from real evidence. Never place raw payment data or sensitive personal data inside plans.

### 16.2. Sample Audit Event

```json
{
  "audit_event_id": "[unique-id]",
  "correction_id": "CORR-2026-001",
  "batch_id": "CORR-2026-001-B03",
  "actor": "[service-account-or-user]",
  "approver": "[approved-identity]",
  "occurred_at": "[UTC timestamp]",
  "entity_type": "payment",
  "entity_ref": "[masked-or-protected-reference]",
  "action": "reconcile_result",
  "reason": "[incident reference and business reason]",
  "before": "[masked value or secure reference]",
  "after": "[masked value or secure reference]",
  "source_evidence": "[evidence reference]",
  "code_version": "[correction tool version]",
  "result": "SUCCEEDED",
  "correlation_id": "[correlation-id]"
}
```

This JSON is an illustrative record. Real audits must write to an access-controlled system with defined retention; never treat manually edited JSON files as sole evidence for production corrections.

## 17. Runbook When Data Divergence Is Detected

Runbooks must guide on-call engineers to stop spread, preserve evidence, and escalate to the right owners.

Reference sequence:

1. Identify alert/incident, domain, scope, tenant, and timeframe.
2. Assess impact on users, transactions, financial data, and retention obligations.
3. If divergence may keep growing, throttle producers/consumers or pause affected flows per approved authority.
4. Preserve logs, event IDs, offsets, transaction references, snapshots, and code/config versions.
5. Confirm authoritative source and domain owner.
6. Run read-only reconciliation within approved scope.
7. Classify mismatches, severities, and unknowns.
8. Prepare correction plan and dry-run report.
9. Obtain approval per risk tier and separation of duties.
10. Execute via batches, checkpoints, idempotency, and stop conditions.
11. Re-run reconciliation and check invariants/downstream side effects.
12. Record audits, notify outcomes, hand open exceptions to owners, and close the incident per criteria.

### 17.1. Stop Conditions

Halt correction immediately if:

- Actual record counts diverge significantly from dry run.
- Authoritative source or mapping keys remain unconfirmed.
- Records changed since snapshot and version checks fail.
- Unexpected duplicates or side effects occur.
- Business invariants or control totals fail.
- Service SLIs/SLOs degrade past allowed thresholds.
- Audit logging, checkpointing, or approval services fail.
- Evidence of out-of-scope access or sensitive data exposure appears.

When halted, preserve execution state and audit evidence, recording completed, partial, and unstarted batches. Never wipe checkpoints or rerun the whole job blindly "to try again."

## 18. Metrics and Alerts for Reconciliation/Correction

Monitor both data quality and the operational impact of reconciliation jobs themselves.

| Group | Suggested metrics | Meaning |
|---|---|---|
| Reconciliation | Records scanned, mismatch counts/rates by type | Scale and categories of divergence |
| Exception queue | Pending count, oldest age, severity, overdue items | Unresolved discrepancies |
| Correction | Planned/approved/executed/succeeded/failed counts | Repair progress and outcomes |
| Safety | Unexpected row counts, invariant failures, stop triggers | Detects anomalous execution |
| Idempotency | Duplicate correction requests, already-applied counts | Retry/rerun safety |
| Audit | Missing audit events, write failures, approval mismatches | Trail completeness |
| Performance | Query latency, DB pool wait, batch duration, lock waits | Impact on production workloads |
| Data quality | Missing/duplicate/mismatch/freshness/aggregate deltas | Domain-level data quality |

Alert on meaningful divergence and overdue exceptions. A tiny mismatch rate in payments can be critical; a high mismatch rate in caches may self-heal. Combine severity, domain, and age instead of relying on total counts alone.

## 19. Bringing the Process into Operational Readiness Review

ORR reviewers must confirm the service can detect and remediate discrepancies without erasing history or triggering extra side effects.

| ORR question | Evidence to inspect |
|---|---|
| Is source of truth defined by domain/field? | Ownership matrix, domain contracts, data flows |
| Are matching keys and time windows clear? | Reconciliation spec, watermarks, sample queries |
| Are mismatch types classified? | Taxonomy, severity model, exception workflow |
| Can reconciliation run read-only? | Job/config, snapshot strategy, dry-run output |
| Can correction plans be reviewed upfront? | Proposed diffs, impact estimates, preconditions, stop conditions |
| Are approvals and separation of duties enforced? | RBAC, approval records, audit policy |
| Are corrections safe to retry? | Idempotency design, checkpoints, duplicate tests |
| Is rollback/compensation suitable? | Recovery procedures, reversal/adjustment design, drills |
| Is the audit trail sufficient to reconstruct actions? | Sample audit events, retention/access controls, integrity evidence |
| Is sensitive data protected? | Data classification, masking, encryption, access audits |
| Do jobs avoid hurting SLIs? | Capacity tests, DB metrics, rate limits, scheduling |
| Do runbooks and owners exist for exceptions? | On-call rosters, escalations, dashboards, incident exercises |

Launch-blocking gaps include: undefined authoritative sources for critical data; inability to distinguish committed operations from indeterminate ones; corrections lacking approvals/audits; inability to dry run; or no recovery path if a correction introduces new drift. Exceptions require authorized risk acceptance, scope, mitigations, and deadlines.

## 20. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Picking source of truth by freshest timestamp | Can overwrite authoritative state with a replica | Define source of truth by domain and field |
| Reconciling before the watermark | False positives due to late events | Define lateness windows and freshness SLOs |
| Comparing unnormalized raw values | False mismatches from timezone/format/precision | Normalize by rule while preserving semantics |
| Comparing total counts alone | Two sets can match counts while differing on records | Compare by key and validate aggregates independently |
| Editing read models directly | Divergence returns on next rebuild | Fix source or rebuild projections |
| Updating/deleting historical ledgers | Destroys transaction traceability | Use linked adjustments/reversals |
| Skipping dry runs | Unknown scope and side effects prior to execution | Generate diffs and expected row counts |
| Self-approving operators | Lacks independent verification | Enforce separation of duties by risk tier |
| Missing idempotency/checkpoints | Retries repeat side effects or rerun finished batches | Persist correction IDs, batch IDs, and execution states |
| Logging sensitive data in audits | Increases data leak risk | Masking, secure references, and access control |
| Checking only script exit codes | Can miss broken invariants or remaining mismatches | Reconcile a second time and verify business outcomes |
| Running heavy reconciliation jobs directly | Degrades production latency and pools | Use snapshots/replicas, batch caps, and capacity tests |

## 21. Process Completion Criteria

A reconciliation and correction process is ready for ORR when it satisfies:

1. Authoritative sources and owners are identified for critical data.
2. Scope, matching keys, time windows, and watermarks are clearly documented.
3. Mismatch types and severities follow consistent definitions.
4. Read-only snapshots/diffs and dry-run reports are supported.
5. Correction plans specify expected outcomes, impacts, preconditions, and stop conditions.
6. Approvals and separation of duties align with risk tiers.
7. Fixes obey domain rules, transaction/version checks, and idempotency where needed.
8. Batching/checkpointing allows pausing, resuming, and pinpointing completed work.
9. Rollback, compensation, or forward-fix aligns with data semantics.
10. Audit trails record actor, approver, reason, before/after references, evidence, versions, and results.
11. Sensitive data is minimized, masked, and stored per policy.
12. Post-fix reconciliation verifies invariants and downstream state.
13. Dashboards, alerts, exception owners, and runbooks are prepared.
14. Evidence from drills or suitable environment tests exists, including mid-batch halts and reruns.

When reconciliation and correction are built as controlled procedures, teams can detect divergence, pinpoint authoritative sources, remediate per business rules, and fully account for every modification. Audit trails and verification evidence equip ORR to evaluate production data integrity and post-incident safety.
