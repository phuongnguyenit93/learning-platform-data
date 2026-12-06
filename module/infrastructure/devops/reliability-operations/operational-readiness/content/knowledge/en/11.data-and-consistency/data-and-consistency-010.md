# Defining Limits and Risks of Manual Data Operations

In production operations, teams occasionally need to modify data directly to fix bugs, reconcile transactions, complete a migration, repair bad records, or restore state after an incident. These operations can resolve issues quickly, yet they can also introduce subtle drift, erase business audit trails, trigger unexpected side effects, or affect far more customers than initially intended.

A manual data operation is any data change initiated or controlled by a human outside standard application-controlled business workflows. Examples include executing direct SQL statements, editing records via admin UIs, running data-fix scripts, replaying messages, updating order statuses, deleting duplicate records, or intervening in operational tables. Whether run from a console, SQL client, or prepared script, risk must be evaluated based on impact and recoverability.

In an Operational Readiness Review (ORR), teams must prove that manual operations have clear limits, accountable owners, appropriate approvals, pre-execution dry-run checks, audit trails, and result verification. A command exiting cleanly does not prove data is right. Verify state in the source system, dependent systems, and user-visible outcomes.

## 1. Identifying Manual Data Operations

### 1.1. Common Operation Types

| Operation type | Example | Key risks |
|---|---|---|
| Editing one or more records | Updating order status, adjusting customer attributes | Selecting wrong records, overwriting newer changes, breaking business rules |
| Deleting data | Deleting duplicates, test data, or expired records | Deleting still-needed data, breaking referential integrity or audit trails |
| Inserting compensatory data | Creating missing records after integration errors | Creating duplicates, missing link keys, or failing to trigger dependent flows |
| Bulk data updates | Normalizing codes, batch status transitions | Larger scope than intended, table locks, database overload |
| Backfills or replays | Replaying events, recomputing derived data | Repeated side effects, wrong event order, load spikes |
| Migrations or conversions | Schema shifts, format or encryption changes | Version incompatibility, half-migrated data, hard rollback |
| Operational state intervention | Marking jobs done, unlocking accounts, resetting counters | Masking root causes, bypassing business controls |
| Admin UI data edits | Support staff changing addresses or statuses | Missing confirmations, overly broad permissions, no reason or evidence logged |

Not all manual operations carry equal danger. A read-only investigative query usually carries lower risk than updates or deletes, yet read queries in production can still cause heavy load, expose sensitive data, or hold locks if misused. Classify both read and write operations by permissions, scale, and impact.

### 1.2. Distinguishing Data Changes from Configuration Changes

Data changes alter stored business state or operational records. Configuration changes alter how applications or platforms behave—such as endpoints, feature flags, timeouts, or policies. The two can interact: a config change can alter how the app writes data, while a data edit can cause a stalled job or workflow to resume.

Within a change plan, separate what is a data change, a config change, and a code/deployment change. Never bundle them into one opaque request that hides full impact from approvers.

### 1.3. Identifying the Authoritative Source

Before editing, know which system holds authority for the target data. An order status may appear in a transactional database, cache, search index, data warehouse, message broker, and partner systems. Not every copy has authority to decide true state.

Editing a derived copy without updating the authoritative source causes edits to be overwritten on the next sync. Editing the authoritative source without emitting events or updating dependents leaves other components displaying stale state. Map the authoritative source and propagation paths before choosing where to act.

## 2. Assessing Risk Before Acting

### 2.1. Blast Radius

Blast radius is the scope of data, users, services, and workflows potentially impacted if an operation errs or exceeds limits. Assess scope across:

- Number of records and share of total data.
- Impacted tenants, customers, accounts, or business segments.
- Involved datastores, tables, partitions, topics, or buckets.
- Services reading or writing that data.
- Triggered background tasks, reports, billing, notifications, or integrations.
- Duration of exposure and propagation to copies.

Updating 20 records can have a massive blast radius if those 20 represent critical financial transactions. Conversely, updating millions of derived, rebuildable, well-tested records may carry lower risk. Never use row count alone as a risk metric.

### 2.2. Severity Classification

Evaluate using an impact-and-likelihood matrix:

| Tier | Characteristics | Illustrative minimum controls |
|---|---|---|
| Low | Bounded read-only queries, non-sensitive data, zero side effects | Owner-executed, capped queries, avoid abnormal production load |
| Medium | Recoverable edits to few records, clear scope, post-checks | Ticket/change record, independent review, snapshots or before/after records |
| High | Bulk edits/deletes, customer or transaction data, multi-service impact | Data/business owner approval, dry run, backup/restore plan, two-person control, change window |
| Critical | Irreversible operations, critical financial/identity data, wide impact, or legal obligations | Authorized executive/lead approval, specialist risk review, representative testing, live monitoring, proven halt and recovery plans |

This is a reference model. Organizations must define exact tiers, approvers, and controls per internal policy. If impact is unknown or the authoritative source is unclear, treat that as a gap to resolve before writing any data.

### 2.3. Evaluating Data Sensitivity and Obligations

Operations may touch personal data, payment details, customer profiles, health data, trade secrets, or contract/compliance-bound records. Verify access rights, usage purpose, log exposure, retention periods, approvals, and notification duties if data is altered or exposed.

Never export full production data to personal machines solely to draft scripts. Extract only necessary columns, mask or pseudonymize where suitable, store in controlled locations, and purge temp files per policy. Before/after evidence must avoid retaining sensitive data beyond audit needs.

### 2.4. Checking Dependencies and Side Effects

A database change can fire triggers, CDC streams, event publishers, cache invalidation, search indexing, webhooks, notifications, or batch jobs. Deleting a record may not just drop data—it can break relationships, corrupt reports, or leave orphan states elsewhere.

Before acting, identify:

- Triggers, stored procedures, constraints, and cascade rules.
- CDC streams, outboxes, event buses, and downstream consumers.
- Caches, search indexes, materialized views, and warehouses.
- Scheduled jobs, reconciliation, and retry workers.
- Partner integrations or external actions un-rollbackable via database transactions.

Without knowing side effects, recovery cannot be fully evaluated. Inspect architecture, test in suitable environments, or consult dependent system owners before acting.

## 3. Setting Operational Limits

### 3.1. Record Count Limits

Every write operation must specify a maximum record cap or equivalent stop criterion, grounded in the approved scope rather than what a script could potentially process.

For example, a request to fix 200 transactions using a predicate that could match 20,000 rows is unsafe. Pin down target IDs or strict predicates, run a count query first, compare against expected counts, and abort if caps are exceeded.

Never set a single blanket limit like 100 or 1,000 rows for all systems. A small table may handle large batches fine, while a hot table with complex indexes or tight replica lag tolerances requires much smaller batches.

### 3.2. Time and Load Limits

Cap runtime duration, transaction hold times, CPU, I/O, lock waits, connections, and update rates. A logically accurate fix can still cause an outage by holding prolonged table locks, spiking replication lag, or exhausting connection pools.

Schedule change windows around actual traffic, avoiding peaks and competing maintenance jobs. Never assume nights are automatically safe: batch jobs, backups, or reconciliations often run then.

### 3.3. Business Scope Limits

Scope strictly by tenant, customer, timeframe, status, or transaction group. Avoid vague filters like "all errored records" when error states are ill-defined. Partition by tenant or shard to contain blast radius and simplify verification.

For ordered data, define time windows or watermarks. For relational data, specify parent/child record sets and update order so orphan records or constraint failures do not occur.

### 3.4. Rate and Batch-Size Limits

For bulk actions, processing in bounded batches controls load and creates checkpoints between waves. Test batch sizes and rates under representative conditions. Monitor locks, latency, replica lag, queue backlogs, and error rates after every batch.

Never accelerate merely because the first batch ran fast. Effects accumulate as caches invalidate, WAL grows, indexes update, or downstream consumers bog down. Build in pauses and stop thresholds.

### 3.5. Permission and Access Duration Limits

Execution accounts require least privilege restricted to target schemas, tables, and actions. Separate read, write, and admin roles where possible. Grant time-bound access tied to tickets and revoke upon completion.

Never use application service accounts or cluster superuser accounts when a narrower role suffices. For privileged operations, use documented break-glass workflows with full auditing and post-use review.

## 4. Pre-Execution Controls

### 4.1. Change Request and Business Justification

Every production operation must clearly record:

- The problem being solved and why normal application flows cannot handle it.
- Impacted service, environment, data source, and data types.
- Business owner, technical owner, and executor.
- Scope, record selection predicates, and expected counts.
- Impact on dependent systems and users.
- Execution window, stop duration, and abort conditions.
- Pre-checks, recovery paths, and completion criteria.
- Evidence to capture and its controlled storage location.

Business justification must be concrete enough for approvers to see why the change is necessary rather than merely stating "fix data."

### 4.2. Approval and Two-Person Control

Requesters must not self-approve high-risk operations. Depending on severity, obtain sign-off from data owner, service owner, business owner, DBA, security, or risk owners.

For large blast-radius or hard-to-reverse actions, enforce two-person control: one prepares and explains the operation while a second independently verifies scope, predicates, and dry-run output before authorizing execution. An observer may monitor live during execution.

Approvals tie to exact artifacts: script or commit hash, environment, filter predicates, count caps, and execution window. Any post-approval change to script or scope requires re-review.

### 4.3. Read Queries and Dry Runs

Before running writes, prepare read-only queries to pinpoint exact target records. Verify:

- Record counts and distributions by status/tenant/time.
- Representative samples, including edge cases.
- Foreign key links and related records.
- Current values versus projected post-change values.
- Conditions that must remain untouched.

Dry runs should output a forecast report: affected record counts, necessary IDs or reference keys, masked before/after values, and warnings. If outputs differ from approved scope, halt and investigate.

### 4.4. Verifying Environment and Data Source

Before executing, double-check account/project, hostname, database, schema, tenant, role, and environment. Never trust connection profile aliases or terminal prompts alone. Destructive operations should require independent confirmation such as matching environment or resource IDs against the ticket.

Verify whether queries target primary or replica, whether read-only endpoints are active, and replica freshness. Never run write commands against replicas or ambiguous endpoints.

### 4.5. Verifying Backups and Recoverability

Before operations risking data loss or overwrites, verify accessible backups/snapshots or pre-change captures exist. Confirm the latest backup completed and can be restored. For small record groups, securely capture before/after states ready for reapplication.

Backups are not automatic rollbacks. Restoring an entire database wipes valid transactions occurring afterward. Decide recovery granularity upfront: transaction rollback, selective record restoration, point-in-time recovery into a staging environment, or forward-fix/compensation.

### 4.6. Reviewing Scripts and Statements

Review scripts like software changes: versioned, authored, peer-reviewed, explicitly parameterized, safely logged, and equipped with stop triggers. Never concatenate untrusted inputs into SQL. Use parameterized queries and least privilege.

Check:

- Do `WHERE` clauses include sufficient identity keys and scope bounds?
- Could missing conditions accidentally update every row?
- Are `NULL`, timezones, data types, and collations handled accurately?
- Are triggers, cascades, generated columns, or constraints affected?
- Are transaction boundaries and mid-flight error handlers defined?
- Is rerun behavior safe; if not, how are accidental reruns blocked?
- Do outputs and logs leak sensitive data?

## 5. Safe Execution with Transactions and Batches

### 5.1. Using Transactions Where Suitable

Transactions group multiple changes into one commit/rollback unit where supported by the engine and operation. The illustrative example below uses placeholders and must be adapted, reviewed, and tested on your actual DBMS:

```sql
BEGIN;

-- Verify target record count before updating.
SELECT COUNT(*)
FROM orders
WHERE order_id IN (:approved_order_ids)
  AND status = 'PENDING_REVIEW';

-- Update only the approved ID set.
UPDATE orders
SET status = 'REQUIRES_RECONCILIATION',
    updated_at = CURRENT_TIMESTAMP
WHERE order_id IN (:approved_order_ids)
  AND status = 'PENDING_REVIEW';

-- Verify affected row count and post-update status.
SELECT order_id, status
FROM orders
WHERE order_id IN (:approved_order_ids);

-- COMMIT only after verifying results per procedure.
-- If any mismatch occurs while the transaction is open, ROLLBACK.
```

In live operations, never leave transactions open while waiting on approvals or long discussions. Capture client/driver row counts, watch locks, and track transaction duration. Some DDL statements or engine features auto-commit or resist rollback; verify exact DBMS behavior.

### 5.2. Optimistic Concurrency and State Preconditions

To avoid overwriting fresh application or user writes, guard updates with current state or version checks. Example:

```sql
UPDATE customer_profile
SET contact_status = 'VERIFIED',
    version = version + 1
WHERE customer_id = :customer_id
  AND contact_status = 'PENDING'
  AND version = :expected_version;
```

If affected rows equal 0, the record changed or no longer meets preconditions. Never drop version guards just "to make the update go through"; re-read state and evaluate the conflict.

### 5.3. Batching Large Datasets

For bulk updates, batch by stable keys or time slices. Every batch requires count, duration, rate, and checkpoint caps. After each batch, inspect row counts, errors, latency, locks, replication lag, and downstream backlogs.

Avoid batch patterns that:

- Repeatedly full-scan the table per batch.
- Use offset pagination over live-mutating rows, skipping or repeating records.
- Hold giant transactions inflating locks and logs.
- Run parallel workers over overlapping records without locking or idempotency.
- Outpace replication or downstream consumer capacity.

If a batch fails mid-way, know which batches committed, which remain pending, and how to resume without duplicating side effects. Persist durable checkpoints and operation identifiers.

### 5.4. Idempotency and Re-runnability

An idempotent operation yields identical final state when repeated under defined conditions. This protects against script timeouts or uncertain commit outcomes.

Idempotency designs can use:

- An operation log table with unique operation IDs.
- Pre-update status predicates.
- Unique constraints or idempotency keys.
- Well-defined upserts that do not overwrite newer data unexpectedly.
- Batch checkpoints tracking processed records.

Never assume an `UPDATE` is idempotent merely because repeating it adds no new rows. Refreshing timestamps, incrementing counters, emitting events, or calling external APIs can trigger repeated side effects on every run.

### 5.5. Locking and Isolation

Transaction isolation, row locks, and table locks affect concurrent application writes. Overly broad or prolonged locks stall live requests, cause timeouts, and trigger retry storms. Understand isolation levels, deadlock behavior, lock timeouts, and victim selection.

When locking is necessary, minimize locked rows and duration. Avoid manual operations at peak hours without load test proof of safety. Monitor lock waits, deadlocks, long-running transactions, and replica lag during execution.

## 6. Handling Side Effects and Dependent Systems

### 6.1. Triggers, CDC, and Events

A single SQL statement can fire triggers or CDC, emitting events to consumers. Modifying data without understanding these flows can send erroneous notifications, corrupt search indexes, or re-trigger payments.

Before acting, determine which events fire, which consumers listen, and whether manual edits should emit business events. Never fabricate events merely to force downstream updates without understanding schema, ordering, idempotency, and event contract ownership.

### 6.2. Caches and Derived Data

After updating an authoritative source, caches may hold stale values and search indexes or materialized views may need rebuilds/reindexing. Have invalidation or regeneration procedures ready and monitor resulting load. Never edit caches or indexes directly as if they were authoritative unless explicitly specified by architecture.

### 6.3. External Transactions

Payments, emails/SMS, provisioning, or partner APIs sit outside local database ACID transactions. Updating order status manually without reconciling with the payment provider leaves internal state misaligned with real settlements.

For external side effects, define status lookups, idempotency keys, compensations, and authorized operators. Never assume database rollbacks undo completed payments or sent emails.

### 6.4. Update Ordering and Eventual Consistency

Some operations span multiple systems in sequence. Specify which is authoritative, which are copies, retry logic, and completion criteria. Where eventual consistency applies, define convergence windows and how stuck syncs are detected.

## 7. Rollback, Compensation, and Recovery

### 7.1. Rollback vs. Compensation

Rollback reverts changes to prior state within supported boundaries—such as an uncommitted transaction or restoring saved values. Compensation executes a new business action offsetting prior impact—such as refunding a settled payment or emitting a corrective event.

Not every operation can be reversed. Propagated deletions, sent emails, settled payments, or partner notifications cannot simply be undone. Those require business compensation workflows and approvals.

### 7.2. Choosing Recovery by Scope

| Approach | When suitable | Limitations to understand |
|---|---|---|
| Transaction rollback | Uncommitted changes where DBMS supports it | Cannot undo side effects outside transaction |
| Restore before/after values | Small record sets with safely saved prior values | Must handle newer mutations occurring after the fix |
| Run inverse fix script | Exact inverse transform exists and data stayed static | Not all transforms have exact mathematical inverses |
| Point-in-time recovery | Widespread corruption needing pre-incident state | May wipe valid transactions committed afterward |
| Restore to temp env and extract | Selective restoration from backups | Must reconcile to avoid overwriting newer data with stale data |
| Business compensation | External side effects occurred, technical rollback impossible | Needs business owner, reconciliation, and dedicated audit trail |

### 7.3. Capturing Before/After State

For risky operations, capture snapshots or pre-operation values sufficient to restore. Store only needed fields, encrypted and access-restricted. Tag records with operation ID, timestamp, script version, and key lists.

After execution, record new outcomes and statuses. Never dump full sensitive payloads into logs; store checksums, counts, internal IDs, or references to protected evidence stores.

### 7.4. Conditions Prohibiting Automatic Rollback

Never roll back blindly if applications or users modified records afterward, credentials rotated, or external transactions completed. Rolling back then can wipe valid updates or create new inconsistencies.

Runbooks must specify when to halt and switch to forward-fix or compensation. Whenever current state is uncertain, gather evidence and reconcile first.

## 8. Production Manual Data Operation Workflow

### Step 1: Intake and Classify Request

Record business goal, affected data, risk tier, rationale for manual intervention, and accountable owner. Determine whether standard apps or admin tools can handle it. If bypassing standard flows, justify why.

### Step 2: Confirm Authoritative Source and Scope

Identify database/schema/tenant, authoritative source, target records, dependencies, and side effects. Define maximum caps, timeframes, stop triggers, and user impact.

### Step 3: Prepare Scripts and Recovery Plans

Commit scripts to version control or approved change repositories. Prepare read queries, dry runs, snapshots or before/after captures, transaction/batch strategies, and rollback/compensation plans. Specify where logs and evidence will live.

### Step 4: Review and Approve

An independent reviewer verifies predicates, caps, environment, role, projected counts, and recovery plans. Business/data owners approve impact. For critical operations, designate a live observer and execution window.

### Step 5: Pre-Run Verification

Re-verify connections, environment IDs, database roles, timing, backups, system health, and record counts. Execute dry run and compare against approvals. Halt on any discrepancy.

### Step 6: Execute Within Limits

Run the exact approved script and parameters. Monitor row counts, runtime, locks, CPU/I/O, replication lag, queues, error rates, and alerts. Batch when needed; halt if limits are crossed or counts diverge.

### Step 7: Post-Run Verification

Re-read data, reconcile counts and business invariants, and inspect dependent systems, caches, events, and reports. Run independent verification queries matching target criteria. Confirm users or business workflows see expected outcomes.

### Step 8: Close Change and Retain Audit Evidence

Record expected vs. actual counts, timing, script version, executor, observer, outcomes, variances, recovery actions, and evidence links. Revoke temporary permissions, purge temporary data per policy, and update runbooks if gaps emerged.

## 9. Illustrative Example: Fixing Order Status After Integration Bug

Suppose an integration defect left a batch of orders successfully paid at the payment gateway while sitting in `PAYMENT_PENDING` inside the internal database. Support asks to move these orders to paid status so fulfillment proceeds.

**Risks:** updating status without verifying transactions against the gateway risks marking unpaid orders as paid. Replaying events multiple times could trigger duplicate fulfillment orders. Updating too many orders at once could spike database locks and downstream backlogs.

**Authoritative sources:** the payment gateway is authoritative for settled payment confirmation; the order database holds internal order state; the event bus notifies warehouse and invoicing. Teams must match transaction ID, amount, currency, order ID, and settlement status rather than trusting user-submitted lists blindly.

**Limits:** scope includes only reconciled order IDs within a specific timeframe. Dry run must match projected counts, all sitting in `PAYMENT_PENDING`, with zero refunds/chargebacks and zero prior fulfillment events. Any non-matching records route to an exception list rather than being forced through.

**Execution controls:** DBA and business owner review the versioned script. Updates use current-status preconditions, appropriate transactions or small batches, and an operation ID blocking reruns. Events emit via the outbox or approved path with consumer idempotency keys. An observer watches database latency, locks, queue lag, and error rates.

**Verification:** post-update, reconcile order counts against gateway settlements, checking order state, event outbox, warehouse state, and invoices. Close the change only once all systems align per business rules. Non-matching cases move to exception handling.

**Recovery:** if mis-updates are caught before events process, restore prior state from captured before-records and verify transactions. If events already triggered warehouse picking or invoicing, coordinate business compensation and side-effect reconciliation rather than simply flipping the database backward.

This illustrates how one data edit impacts multiple systems and requires identifying authoritative sources, limits, side effects, and recovery conditions beforehand.

## 10. Access Control, Auditing, and Emergency Response

### 10.1. Least Privilege and Temporary Access

Execution accounts must hold permissions strictly scoped to target schemas, tables, and operations. Use traceable individual accounts or identities; never share credentials. Grant time-bound access and revoke afterward.

Separate read/dry-run permissions from write permissions where platforms allow. Approvers need not hold execution rights. High-risk operations may require dual identities or tool-enforced approvals.

### 10.2. Audit Trail

Audit trails must capture:

- Who requested, approved, prepared, and executed.
- Timestamp, environment, database/resource ID, and active role.
- Script/version/hash, parameters, and operation ID.
- Expected counts, actual counts, and outcomes.
- Queries or before/after evidence in data-protected form.
- Variances, errors, retries, rollbacks/compensations, and related decisions.

Store audit logs with proper access controls and tamper/delete protections per organizational policy. Never log passwords, tokens, or unnecessary personal data.

### 10.3. Break-Glass During Incidents

Critical incidents may demand urgent intervention before full standard workflows finish. Break-glass must have activation criteria, authorized personnel, scoped permissions, monitoring, auditing, and post-incident review.

Even in emergencies, maintain baseline safeguards: verify environment and data source, bound scope, capture before/after evidence, involve a live observer when feasible, and verify outcomes. Once stabilized, complete the change record, revoke access, and assess whether the fix introduced new risks.

### 10.4. When an Erroneous Edit Is Detected

If a command runs out of scope, exceeds expected impact, or produces unclear results:

1. Halt scripts or remaining batches via prepared stop switches.
2. Do not run further inverse commands before understanding current state.
3. Notify the incident commander/service owner and data owner per severity.
4. Preserve audit logs, operation IDs, outputs, and snapshots/evidence.
5. Determine affected data scope, side effects, and downstream systems that ingested changes.
6. Choose rollback, selective restore, or compensation with authorized owners.
7. Reconcile and verify post-recovery; document lessons and preventive actions.

## 11. Evidence for Operational Readiness Review

| Item | Evidence to prepare | Verification method |
|---|---|---|
| Operation classification | Policy classifying read/write, reversible/irreversible, and risk tiers | Pick a sample operation and verify proper approval level |
| Ownership | Data owner, service owner, executor, and reviewer | Inspect RACI matrix and escalation paths |
| Access control | Roles, temporary access, break-glass, and audits | Verify accounts hold minimal permissions and are traceable |
| Scope | Tickets, filter predicates, row counts, and blast radius | Run dry run and match counts against approval |
| Scripts | Versioning, reviews, parameterization, and stop triggers | Confirm approved script matches executed artifact |
| Recovery | Backups, snapshots, before/after captures, and rollback/compensation plans | Verify restore or selective recovery capability |
| Side effects | Triggers, CDC, events, caches, and downstream mapping | Trace a sample record across dependent systems |
| Execution | Timelines, batch checkpoints, row counts, and metrics | Drill in suitable environment or inspect recent operation evidence |
| Verification | Invariants, reconciliation, post-checks, and owner sign-off | Cross-check authoritative source, copies, and business outcomes |
| Audit | Logs, approvals, operation IDs, and evidence locations | Verify an outsider can reconstruct who did what and when |

### 11.1. Evaluation Criteria

A data operation process can be considered ready when:

- Operations are classified with defined approval authorities.
- Authoritative sources, blast radius, and side effects are known.
- Limits exist for counts, duration, rates, and stop conditions.
- Dry runs and checks verify environment and target records.
- Scripts are reviewed, versioned, and traceable.
- Backup/rollback/compensation matches reversibility.
- Live observers, dashboards, and runbooks cover production impact.
- Post-operation checks verify both data and dependent systems.
- Audit trails, temporary-access revocation, and exception handling exist.

If the authoritative source is unknown, no viable recovery exists, or operations lack bounds, log this as a critical gap before permitting execution.

## 12. Sample Data Operation Runbook Template

This template standardizes required details; adapt to organizational tools and policies.

```yaml
data_operation:
  operation_id: <unique-change-id>
  service: <service-id>
  environment: production
  purpose: <business-reason>
  source_of_truth: <system-and-data-owner>
  data_scope:
    entity: <table-or-entity>
    selection_reference: <approved-query-or-id-list>
    expected_records: <count>
    maximum_records: <approved-limit>
  risk:
    severity: <low|medium|high|critical>
    blast_radius: <impact-description>
    downstream_effects: <dependency-list>
  controls:
    requester: <role-or-person>
    approver: <role-or-person>
    executor: <role-or-person>
    reviewer: <role-or-person>
    script_version: <commit-or-hash>
    dry_run_evidence: <link>
    backup_or_before_state: <link>
    stop_conditions: <conditions>
  execution:
    window: <approved-window>
    batch_size: <tested-value>
    rate_limit: <tested-limit>
    monitoring: <dashboard-link>
  recovery:
    method: <rollback|restore|compensation|forward-fix>
    runbook: <link>
  verification:
    post_checks: <query-or-checklist-link>
    reconciliation: <evidence-link>
    result: <pending|passed|failed>
  audit:
    started_at: <timestamp>
    completed_at: <timestamp>
    actual_records: <count>
    evidence_location: <protected-link>
```

Templates must omit real data values or secrets. `selection_reference` should point to a reviewed query/script in a controlled repository, not merely an unversioned SQL snippet pasted in a ticket.

## 13. Pre-, During-, and Post-Operation Checklists

### Before Execution

- [ ] Business reason documented and explains why manual action is required.
- [ ] Authoritative source and owner identified.
- [ ] Blast radius, sensitive data, and side effects assessed.
- [ ] Caps set on record counts, time, batch size, rate, and stop conditions.
- [ ] Environment, database/resource ID, and role verified.
- [ ] Read queries, dry runs, and expected counts completed.
- [ ] Script/version reviewed and approved for the exact scope.
- [ ] Backup/before-state and rollback/compensation plans ready.
- [ ] Observer, dashboards, and runbook in place.

### During Execution

- [ ] Execute exact approved script and parameters.
- [ ] Track row counts, batch checkpoints, and operation IDs.
- [ ] Monitor latency, locks, CPU/I/O, replication lag, and downstream backlogs.
- [ ] Halt if limits trip or outputs diverge from dry run.
- [ ] Never expand scope or raise throughput without review.
- [ ] Record errors, retries, and any mid-run decisions.

### After Execution

- [ ] Re-read and verify authoritative source data.
- [ ] Check business invariants, constraints, and data relationships.
- [ ] Reconcile events, caches, search indexes, and dependent systems.
- [ ] Confirm outcomes with business/data owners.
- [ ] Record actual counts, timestamps, and before/after evidence.
- [ ] Revoke temporary permissions and purge temporary data per policy.
- [ ] Close change record or open incident/follow-up on divergence.
- [ ] Update runbooks and guardrails if gaps surfaced.

## 14. Common Pitfalls

**Running UPDATE or DELETE before viewing target records.** Predicates may match wider than expected. Always run read queries/dry runs, inspect row counts, and enforce maximum caps.

**Relying on transactions as the sole safety net.** Transactions do not protect external side effects, replace backups, or cover all DDL/operations. Know DBMS and dependency semantics.

**Editing copies instead of the authoritative source.** Caches or search indexes get overwritten on subsequent syncs. Identify authoritative sources and propagation paths.

**Overlooking triggers and events.** One update can send notifications or trigger downstream transactions. Trace side effects beforehand.

**Rerunning scripts after timeouts without knowing commit status.** Can create duplicates or repeat side effects. Use operation IDs, idempotency, and checkpoints to verify state.

**Uncapped batches or rates.** Operations cause locks, replica lag, and downstream overload. Test batch sizes, rate limits, and stop triggers.

**Rolling back via full backup restoration.** Can wipe valid transactions committed after the snapshot. Pick transaction rollback, selective recovery, or compensation by scope.

**Self-approving executors.** Lacks independent review and raises scope-error risk. Enforce separation of duties per risk tier.

**Skipping post-run verification.** Successful row counts do not prove business state is accurate. Reconcile authoritative sources and dependent systems.

**Putting sensitive data in evidence.** Audit trails must reconstruct actions without copying full personal records or secrets into tickets/logs.

## 15. Maintaining Control Across the Service Lifecycle

Manual data operations usually signal application bugs, migrations, or support workflows missing edge-case coverage. After each intervention, examine whether root causes can be fixed in application code, admin tools, or automated workflows to cut direct manual intervention.

Service owners and data owners should periodically review:

- Manual operations executed, their frequency, and underlying error categories.
- Active special accounts and privileged permissions.
- Stale scripts, unowned queries, or outdated workflows.
- Changed side effects and dependencies.
- Rollback/restore drill results and selective recovery capabilities.
- Audit findings, data divergence, and open remediation actions.

Standardize repetitive interventions into internal tools with input validation, previews, caps, approvals, auditing, and post-checks. Automation does not eliminate risk; tools still need least privilege, tests, versioning, and scope controls.

Service profiles should link to data operation policies, runbooks, reviewed scripts, authoritative sources, dashboards, backup/restore procedures, and approval contacts. When handover recipients know which actions are permitted, where boundaries lie, who is accountable, and how outcomes are verified, teams can handle production exceptions while protecting data integrity, consistency, and auditability.

Manual data operations should only occur when purpose, scope, and risks are clear. Bounding counts, duration, permissions, and side effects; checking upfront with dry runs; executing under supervision; and verifying while retaining evidence keep a routine data fix from escalating into a major incident.
