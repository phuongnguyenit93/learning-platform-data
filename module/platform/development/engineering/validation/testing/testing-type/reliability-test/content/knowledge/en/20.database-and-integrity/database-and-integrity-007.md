# Detecting Incomplete, Duplicate, or Broken-Relationship Records

## Objectives

A system may keep returning HTTP 200 while the database reports healthy, yet business data is already corrupted. An order might exist without order items; a payment might be recorded twice after a retry; a child record might reference a deleted parent; or a workflow might complete only halfway after a process crash. These bugs are often harder to detect than availability outages because they linger silently and propagate into reports, reconciliation, and downstream services.

Reliability testing must verify that creates, updates, deletes, retries, failovers, and recoveries always preserve defined data invariants. Detecting incomplete, duplicate, or broken-relationship records is not just running a query for anomalous rows. The team must know which states are valid in the business lifecycle, how long records may legitimately stay pending, which source is authoritative, and when a discrepancy becomes an actionable violation.

This lesson belongs to the **Database and Integrity** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It guides how to define invariants, detect orphan/duplicate/partial records, distinguish transient states from durable bugs, verify keys and relationships, reconcile data across services, design fault injection around transactions and event processing, and collect evidence after crashes/failovers/restores. The goal is to prove the system neither loses, duplicates, nor corrupts business data under failure modes within test scope.

## 1. Three Integrity Defect Categories to Detect

### Incomplete (Partial) Records

Incomplete records occur when part of a workflow has been persisted while mandatory follow-up steps have not completed, without a valid pending state or a continuation/compensation process.

Examples:
- An order is created without any order items.
- A payment intent remains in processing past its deadline without a provider reference or lookup result.
- A reservation is recorded, yet the corresponding order does not exist.
- A header row is saved while child rows were missed due to faulty transaction boundaries.
- A workflow records a completed state without creating its required outbox event.

### Duplicate Records

Duplicate records occur when a single logical operation creates multiple entities or side effects beyond contract.

Examples:
- One idempotency key creates two orders.
- A payment request is retried and creates two provider charges.
- A consumer reprocesses an event and creates two shipments.
- Two workers concurrently create reservations for the same order.
- An import job re-runs and re-inserts the same external reference.

### Broken Relationships

Broken relationships occur when references or invariants across entities no longer hold.

Examples:
- An order item references a non-existent order.
- A payment points to an order belonging to a different tenant.
- A ledger debit lacks a matching credit per invariant.
- A foreign key is technically valid yet the business relation is wrong.
- A parent is soft-deleted while the child is still treated as active.
- Event sequences skip or reorder, corrupting projections.

All three categories can appear together. A retry creating a duplicate payment can simultaneously unbalance the ledger and leave the order in an inconsistent state.

## 2. Defining Invariants Before Hunting for Bugs

An invariant is a condition that must always remain true for valid data states. Without defined invariants, queries hunting for duplicates or orphans can falsely flag legitimate states.

A good invariant should:
- Have clear entity and tenant scope.
- Describe business conditions, not just column structures.
- Specify when it is evaluated.
- State valid exception states.
- Define data sources and calculation logic.
- Have an accountable owner.
- Specify the action taken on violation.

### Sample Invariants

| Domain | Invariant | Violation Symptom |
|---|---|---|
| Order | Confirmed orders must have at least one valid item | Header lacks items past the settling window |
| Payment | One logical payment has at most one successful provider effect | Multiple charges for the same operation ID |
| Inventory | Available + reserved + consumed reconciles with total stock per model | Total exceeds bounds or goes negative outside policy |
| Ledger | Total debits and credits balance per currency and scope | Unexplained discrepancy |
| Event | ACKed events must yield business outcomes per delivery contract | Offset advances while effect is absent |
| Ownership | Child records belong to the right parent and tenant | Cross-tenant reference |
| Workflow | Terminal state must be completed, failed, or compensated | Overdue processing without lease/owner |

Not every entity needs children at creation time. For example, a draft order may legitimately lack items for a valid window. Invariants must tie to state and deadlines to avoid misclassifying intermediate states as errors.

## 3. Distinguishing Data Structure from Business Correctness

Database constraints prevent many bugs, yet cannot express every invariant.

### Structural Integrity

- Unique primary keys.
- Foreign keys referencing existing rows.
- Unique constraints enforced.
- Valid NOT NULL and CHECK constraints.
- Correct data types and formats.
- Appropriate referential actions on delete/update.

### Business Integrity

- Payment amount matches order total per pricing rules.
- An order does not carry multiple successful payments beyond policy.
- Reservations do not exceed allocatable stock.
- Ledger entries have matching counterparts in type and currency.
- Workflow state transitions are valid.
- Entities belong to the proper tenant and account.
- One event produces only one logical business effect.

Structural integrity is the baseline; business integrity requires additional checks in applications, transactions, reconciliation jobs, or invariant checkers.

## 4. Incomplete Records: Valid Intermediate State or Anomaly?

Not every unfinished record is an error. Distributed systems regularly use intermediate states like CREATED, PENDING, PROCESSING, AWAITING_CONFIRMATION, or COMPENSATING.

An intermediate state is valid only if it has:
- Defined state transitions.
- An owner or continuation mechanism.
- A deadline or maximum age.
- A retry/compensation policy.
- An audit trail.
- A way to determine the final outcome.
- Alerts when deadlines are exceeded.

### Classification by State Age

| State | Age | Interpretation |
|---|---|---|
| Pending within SLA | Within deadline | Potentially valid |
| Processing with heartbeat/lease | Within validity window | Actively being processed |
| Pending past deadline | No further progress | Requires investigation/reconciliation |
| Partial commit under saga | Has compensation steps and owner | Potentially valid workflow state |
| No owner/checkpoint | Cannot resume automatically | Risk of orphan workflow |
| Completed yet missing required artifact | Any | Invariant violation |

Define the settling window before evaluating. Inspecting immediately after order creation in an asynchronous workflow can raise false alarms before consumers finish processing.

## 5. Relationship Models and Orphan Patterns

In relational models, an orphan is typically a child row lacking a valid parent. Business relationships, however, extend beyond foreign keys.

### One-to-Many Relationships

For instance, an order having multiple order items:
- Order is the parent.
- Order item is the child.
- Each item must reference an existing order.
- A confirmed order must satisfy minimum item rules.

### Many-to-Many Relationships

For instance, users and roles:
- Join table must reference both sides.
- Duplicate pairs can cause duplicate permissions or skewed analytics.
- Cross-tenant links may satisfy FKs yet violate business scope.

### Cross-Service Relationships

One service stores orders while another stores payments or shipments. Cross-database foreign keys do not exist. Verify via stable business IDs, event IDs, correlation IDs, or reconciliation contracts.

### Forms of Orphans

- Dangling reference: reference points to a missing target.
- Orphan child: child exists while parent is gone.
- Orphan external effect: provider executed an action without a corresponding internal record.
- Orphan workflow: pending state lacks worker/lease/checkpoint.
- Orphan event: event cannot be linked to a valid aggregate or operation.
- Orphan file/object: metadata lacks the object or object lacks metadata per contract.

## 6. Queries to Detect Orphan Records

For parent-child relationships within the same database, use LEFT JOIN or NOT EXISTS.

Example detecting order items without an order:

~~~sql
SELECT oi.id, oi.order_id
FROM order_items oi
LEFT JOIN orders o ON o.id = oi.order_id
WHERE o.id IS NULL;
~~~

Or using NOT EXISTS:

~~~sql
SELECT oi.id, oi.order_id
FROM order_items oi
WHERE NOT EXISTS (
  SELECT 1
  FROM orders o
  WHERE o.id = oi.order_id
);
~~~

Include tenant scope, soft-delete semantics, and partition/shard boundaries where applicable. If a parent is legitimately soft-deleted, naive queries can misclassify it. If data is sharded, ensure queries span the proper scope.

### Checking Children Mismatching Parent State

~~~sql
SELECT o.id, o.status, COUNT(oi.id) AS item_count
FROM orders o
LEFT JOIN order_items oi ON oi.order_id = o.id
WHERE o.status IN ('CONFIRMED', 'FULFILLED')
GROUP BY o.id, o.status
HAVING COUNT(oi.id) = 0;
~~~

This query is accurate only if the contract mandates items for those statuses. Account for order types, cancellations, migrations, and historical records.

### Queries Are Detectors Only

Query results must be:
- Scoped by time and tenant.
- Cross-checked against the state machine.
- Filtered to exclude pending states still within deadline.
- Stored with sample IDs and snapshot/time windows.
- Screened for false positives.
- Never used to automatically delete or mutate records without investigation.

## 7. Detecting Duplicate Records

Duplicates can be identified by primary key, business key, idempotency key, or a combination of attributes.

### Duplicates by Business Key

For example, one external transaction reference should bind to a single payment:

~~~sql
SELECT provider_name, provider_reference, COUNT(*) AS row_count
FROM payments
GROUP BY provider_name, provider_reference
HAVING COUNT(*) > 1;
~~~

### Duplicates by Logical Operation

~~~sql
SELECT tenant_id, idempotency_key, COUNT(*) AS row_count
FROM operation_ledger
GROUP BY tenant_id, idempotency_key
HAVING COUNT(*) > 1;
~~~

If the schema already enforces a unique constraint, this query may return nothing on the current database, yet remains valuable when auditing imported data, replicas, historical snapshots, or legacy systems.

### Duplicates Are Not Always Identical

Two records sharing customer, amount, and close timestamps can be two legitimate transactions. Use business identities:
- Logical operation ID.
- Provider reference.
- Order key.
- Event ID.
- Tenant scope.
- Sequence/version.
- Idempotency key.

Never auto-delete duplicates before identifying the canonical record, external side effects, and downstream dependencies.

## 8. Detecting Partial Records and Incomplete Workflows

Partial records typically arise when write steps span multiple transactions or multiple services.

Example:
1. Order header commits.
2. Application crashes before writing order items.
3. Workflow lacks a checkpoint to resume.
4. Order remains in an invalid state.

Another case:
1. Order and items commit.
2. Outbox event is not written because it sat outside the transaction.
3. Consumers never receive the event.
4. Downstream shipment is never created.

### State-Machine-Based Detectors

Do not check only for NULL columns. Cross-check:
- Current state.
- Valid preceding state transition.
- Required child/artifact.
- Last progress timestamp.
- Owner/lease.
- Checkpoint.
- Retry count.
- Compensation status.
- Deadline.

### Partial Record Reports

A finding should record:
- Entity ID and tenant.
- Current state.
- Violated invariant condition.
- Age and last progress.
- Missing artifacts/children.
- Related event/transaction references.
- Inspected data sources.
- Whether auto-recoverable or requiring manual intervention.
- Impact severity and confidence.

## 9. Unique Constraints and Race Conditions

Application-level checks before inserting do not adequately protect uniqueness under concurrent requests.

Example:
1. Worker A checks that idempotency key K does not exist.
2. Worker B also checks that K does not exist.
3. A inserts the operation.
4. B inserts the operation.
5. Without a unique constraint or atomic claim, both succeed.

### Safeguards

- Database unique constraints on business keys.
- Atomic insert-if-absent/upsert per database semantics.
- Transactions with appropriate isolation.
- Compare-and-swap or version checks.
- Durable idempotency ledgers.
- Handling unique conflicts by reading the existing record and returning the same result.

Do not rely on SELECT-then-INSERT alone when concurrency is possible.

### Distinguishing Valid Conflicts from Duplicates

If two requests share an idempotency key with different payloads, do not blindly return the old result. Compare request fingerprints and report a conflict. The same key represents the same logical operation only when payload and scope match contract.

## 10. Transaction Boundaries and Partial Commits

Transactions protect atomicity across participating resources. If a workflow updates multiple tables in the same database, group mandatory changes into a single transaction when semantics permit.

Example for order header and items:

~~~sql
BEGIN;

INSERT INTO orders(id, tenant_id, status)
VALUES (:order_id, :tenant_id, 'DRAFT');

INSERT INTO order_items(order_id, product_id, quantity)
VALUES
  (:order_id, :product_a, :quantity_a),
  (:order_id, :product_b, :quantity_b);

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = :order_id;

COMMIT;
~~~

If the transaction rolls back, changes inside the transaction do not partially commit. However:
- Triggers may produce external side effects depending on the system.
- External API calls do not automatically roll back.
- Message publishing may happen outside the transaction.
- Database durability across failover depends on replication/commit policy.

Do not keep transactions open waiting on external services. For multi-service workflows, use saga/outbox/inbox and well-defined intermediate states.

## 11. Foreign Key, Unique, and Check Constraints

Database constraints are strong safeguards because they execute close to the data and handle concurrency better than application checks.

### Foreign Keys

Ensure child references point to valid parents within schema and enforced constraints. Verify:
- Constraints are enabled/enforced.
- Deferred constraints are validated prior to commit.
- Delete/update actions are appropriate.
- Imports or bulk loads do not bypass constraints.
- Partitioning/sharding does not limit enforcement.

### Unique Constraints

Protect business keys against duplicates. Choose the proper scope—such as tenant + idempotency key rather than global idempotency key if the contract allows reuse across tenants.

### Check Constraints

Protect local invariants like positive quantities or allowed status values. Check constraints generally cannot replace invariants spanning multiple rows or tables.

### When Constraints Are Not Enough

- Ensuring one active payment per order may require state-conditional rules.
- Ledger balancing requires aggregate checks.
- Cross-service references require reconciliation.
- Workflow deadlines require monitors and state machines.
- Event ordering requires sequences/versions.
- External provider effects require provider lookups.

## 12. Soft Deletes and Historical Relationships

Soft deletion marks a record as logically deleted while keeping the row. This impacts orphan and duplicate detectors.

Determine:
- Is a soft-deleted parent still valid for historical children?
- Can an active child reference an inactive parent?
- Do unique keys include soft-deleted rows?
- Does restoring a parent restore its children?
- Do hard deletes cascade or archive?
- Does audit history retain references to archived entities?

An orphan query must distinguish non-existent parents, soft-deleted parents, and parents archived to external storage. Do not treat every link to an inactive parent as a bug if history requires preserving relationships.

## 13. Broken Business Relationships Despite Valid Foreign Keys

A foreign key only confirms the referenced row exists, not that the business relationship is valid.

Examples:
- A payment belongs to Tenant A's order, yet payment `tenant_id` is B.
- A shipment references the right order ID, yet the shipping address belongs to another customer.
- A ledger entry references an existing account in the wrong currency.
- An event uses a valid aggregate ID with an obsolete version.
- A child row points to a parent superseded by another canonical entity.

### Business Relation Checks

- Tenant/account ownership.
- Currency and amount compatibility.
- Parent-child state compatibility.
- Aggregate version monotonicity.
- Event sequence continuity.
- Temporal validity.
- Authorization scope.
- Source-of-truth consistency.

Express invariants at the domain level and enforce them via queries, application validation, or reconciliation jobs.

## 14. Cross-Service Data Reconciliation

When each service owns its own database, cross-database foreign keys are impossible. Stable IDs and reconciliation are required.

Example for orders, payments, and shipments:
- Order service holds order ID and total.
- Payment service holds payment reference, amount, and outcome.
- Inventory service holds reservations.
- Shipping service holds shipment references.

### Reconciliation Rules

- Confirmed orders require payment success or an accepted payment status.
- Successful payments must link to the matching order and amount.
- Reservations must bind to active orders.
- Shipments must not be created for ineligible orders.
- Cancelled orders must release reservations or enter an exception state.
- One provider transaction must not bind to multiple logical payments beyond contract.

### Process

1. Choose a consistent snapshot/time window.
2. Fetch the list of logical operations from the authoritative source.
3. Gather corresponding records from each service.
4. Join using stable IDs/references.
5. Check amounts, currencies, tenants, states, and sequences.
6. Classify missing, duplicate, mismatch, pending, and unknown.
7. Wait out the settling window if async workflows remain valid.
8. Generate findings for mismatches past deadline.
9. Assign owners and archive evidence.
10. Re-run reconciliation after correction/compensation.

Never modify multiple databases using an ad-hoc script lacking audits, idempotency, and a rollback plan.

## 15. Event Processing, Outbox, and Inbox

Partial records and duplicates often appear at the boundary between databases and message brokers.

### Transactional Outbox

Write business updates and outbox events in the same transaction:
- Business state is updated.
- Outbox record is inserted.
- Transaction commits.

The publisher reads the outbox and sends messages. If the publisher crashes after sending yet before marking published, the message may be resent. Consumers need idempotency.

### Inbox/Deduplication

Consumers persist processed event IDs alongside business effects in a single transaction or equivalent atomic mechanism. On redelivery:
- If the event was already processed, do not apply effects again.
- If not yet processed, apply business updates and insert the inbox marker.
- If the transaction rolls back, both marker and effect roll back together.

### Failure Windows

| Failure Point | Risk | Detection/Protection |
|---|---|---|
| Business commits before outbox | Downstream misses the update | Write outbox in the same transaction |
| Published before mark-sent | Duplicate message transmission | Consumer deduplicates by event ID |
| Consumer effect before ACK | Redelivery | Inbox/idempotency |
| ACK before effect commit | Message lost from processing | ACK only after durable effect |
| Schema mismatch | Consumer drops or misprocesses event | Contract validation and DLQ |
| Multiple replays | Duplicate side effects | Stable event IDs and replay policies |

Never assume broker exactly-once semantics automatically extend to databases or external APIs.

## 16. Detecting Unbalanced Ledgers and Numerical Data

Some domains enforce aggregate invariants rather than simple row-level relations.

Ledger example:
- Every journal entry must have total debits equal to total credits within the same currency and scope.
- Posted entries must not be arbitrarily modified or deleted.
- Reversals must reference original entries.
- One logical payment creates only one posting per policy.

Inventory example:
- On-hand, reserved, allocated, and consumed must follow the inventory model.
- Reservations must not exceed available quantities.
- Releasing reservations must be idempotent.
- One order cancellation must not release the same reservation twice.

### Checking Aggregate Invariants

~~~sql
SELECT journal_id, currency,
       SUM(CASE WHEN entry_type = 'DEBIT' THEN amount ELSE 0 END) AS debits,
       SUM(CASE WHEN entry_type = 'CREDIT' THEN amount ELSE 0 END) AS credits
FROM ledger_entries
GROUP BY journal_id, currency
HAVING SUM(CASE WHEN entry_type = 'DEBIT' THEN amount ELSE 0 END)
    <> SUM(CASE WHEN entry_type = 'CREDIT' THEN amount ELSE 0 END);
~~~

Queries must account for rounding, currency precision, reversals, pending entries, and business scope. Avoid strict floating-point equality when the model requires fixed-point/decimal precision.

## 17. Post-Crash, Restart, and Failover Checks

Crashes can strike between two writes, during commit, or after commit before acknowledgement. Failovers can leave primaries and replicas diverging under asynchronous replication.

Verify:
- Uncommitted transactions are rolled back/cleaned up.
- Committed transactions survive recovery per durability contract.
- Operation ledger and business data agree on state.
- Outbox events exist for committed business updates.
- Offsets/consumer states do not trigger unmitigated redelivery.
- Duplicate effects are deduplicated.
- Replica promotion does not drop acknowledged writes outside RPO.
- Recovery creates no new orphans or partial records.
- Reconciliation completes within deadline.

### Transaction Manifest

Before injecting a fault, record the list of logical operations:
- Operation ID.
- Idempotency key reference.
- Entity/business ID.
- Expected state.
- Expected children/relationships.
- Sequence/version.
- Caller acknowledgement.
- Commit evidence if available.
- Timestamp and source.

After recovery, reconcile each operation against authoritative sources. Do not compare only row counts because duplicates and missing rows can cancel out.

## 18. Detecting Duplicates and Orphans at Scale

Full table scans can impose heavy load on production databases. Detectors must be designed so they do not trigger incidents themselves.

### Safe Techniques

- Run on a read replica if consistency suffices and workload allows.
- Batch by primary key or time range.
- Maintain proper indexes on business keys/references.
- Limit concurrency and query timeouts.
- Capture snapshots or use consistent reads when necessary.
- Persist watermarks to resume scans.
- Avoid holding transaction snapshots open too long.
- Fetch only IDs/metadata needed for findings.
- Re-check before repairing or closing findings.
- Monitor query cost, replica lag, and storage pressure.

### Incremental Detection

Recent changes can be checked via `updated_at`, event sequences, or CDC watermarks. However, incremental detectors require periodic full reconciliation to catch:
- Old records silently corrupted.
- Late-arriving events.
- Hard deletes.
- Unreliable timestamps.
- Missed changes caused by faulty checkpoints.

Do not treat a single clean incremental scan as proof the entire dataset is clean.

## 19. Data Repair and Remediation Workflow

Detecting a mismatch does not mean blindly deleting duplicate rows or inserting missing rows. Before modifying data, establish the canonical state and any side effects already executed.

### Remediation Steps

1. Preserve snapshots/evidence before modifying data.
2. Identify the source of truth for each field/entity.
3. Classify the defect: missing, duplicate, orphan, partial, mismatch.
4. Map downstream dependencies and side effects.
5. Select correction, compensation, replay, or manual review.
6. Design idempotent, audited operations.
7. Execute in bounded batches.
8. Verify invariants after every batch.
9. Re-run reconciliation.
10. Record operator, timestamp, and artifacts.

### Do Not Fix by Arbitrary Deletion

A duplicate payment may have charged a real external provider. Deleting an internal row does not refund money. An orphan shipment may already be in transit. Recreating an order item can alter order totals. Determine external state first and apply proper business compensation.

## 20. Fault Injection Matrix for Partial, Duplicate, and Broken Records

| Scenario | Fault Point | Invariant to Verify |
|---|---|---|
| Crash after parent insert | Before child insert | No parent in invalid state; workflow rolls back/resumes |
| Crash mid-batch of children | Within transaction or across batches | No partial state outside contract |
| Concurrent duplicate requests | Before unique insert | One logical operation, one business effect |
| Timeout after commit | After DB commit, before response | Retry with same key returns old result |
| Consumer crash before ACK | After business commit | Redelivery produces no duplicate |
| ACK before business commit | Intentionally misordered | Detector catches lost-effect risk |
| Outbox publish then crash | Before marking published | Redelivery deduplicated |
| Dependency timeout | After external side effect | Status lookup/reconciliation determines outcome |
| Primary failover | During write/commit | Acknowledged records and relations stay within RPO |
| Snapshot restore | Post-backup point | Orphans/duplicates/missing rows detected |
| Concurrent updates | Two writers on same aggregate | Version/invariants remain unbroken |
| Soft-delete parent | While children exist | Historical relation obeys policy |
| Import replay | Re-running same file/batch | Unique business key blocks duplicates |
| Event reordering | Consumer receives older version after newer | Stale event does not overwrite newer state |

Every test must specify expected outcomes before fault injection—never write acceptance criteria after viewing results.

## 21. Sample Test Case: Detecting Partial Orders After Crash

**ID:** DB-INTEGRITY-PARTIAL-ORDER-01

**Objective:** prove a crash midway through order creation does not leave confirmed orders missing items or unowned pending workflows.

**Preconditions:**
- Order header and order item invariants are documented.
- State machine exists for draft/confirmed/failed.
- Transaction or workflow recovery policy is defined.
- Each logical create request carries an operation ID.
- Ability to halt the process at the fault point.
- Queries/reconciliation exist to inspect records.

**Execution:**
1. Record baseline order counts, item counts, and states.
2. Submit create order with operation ID O.
3. Allow the service to write the header and trigger a fault before all items/commit complete.
4. Restart the service or allow transaction recovery to finish.
5. Query the order by O and inspect its state.
6. Run reconciliation across header, items, and event/outbox.
7. If the workflow is designed asynchronously, wait out the defined settling window.
8. Verify the operation has an owner/checkpoint or a failed/compensated state.
9. Retry with the same operation ID if contract allows.
10. Reconcile order count, item count, total amount, and side effects.
11. Re-run the detector to confirm any finding clears.

**Pass Criteria:**
- No confirmed order lacks required items.
- No duplicate orders exist for the same operation ID.
- Partial state exists only with a valid intermediate state, owner, and deadline.
- Outbox/business events align with order state.
- Retries create no duplicate side effects.
- Reconciliation detects all intentionally injected mismatches.
- Evidence links operation ID, transaction, entity, and run.

## 22. Pass/Fail Criteria

| Category | Pass Condition | Fail Condition |
|---|---|---|
| Partial records | Intermediate states have contracts, owners, and deadlines | Partial records persist indefinitely |
| Duplicates | Unique business identity and idempotency preserved | One logical operation creates multiple effects |
| Referential integrity | Parent/child and tenant relations valid | Orphans or cross-scope references |
| Business invariants | States, amounts, versions, and aggregates accurate | Structural FKs valid while business relations fail |
| Transactions | Atomicity preserved within defined boundaries | Partial commits outside contract |
| Event processing | Proper outbox/inbox and ACK semantics | Lost events or duplicate effects beyond contract |
| Recovery | Reconcilable after crash/failover/restore | Mismatches go undetected or unrepaired |
| Detection | Detectors have clear precision and scope | High false positives or missed known faults |
| Remediation | Source of truth, audits, and verification exist | Row edits/deletes destroy evidence or introduce new drift |
| Observability | Findings trace to operation and run | Cannot identify mismatch origin |

Duplicate delivery can be acceptable under at-least-once semantics if business effects are deduplicated. Pending records can be valid inside settling windows. Verdicts must rely on contracts and invariants rather than row counts or message states alone.

## 23. Evidence and Finding Reports

Each finding should capture:
- Finding ID.
- Experiment/Run/Fault ID.
- Entity type, entity ID, and tenant.
- Logical operation ID/event ID.
- Related parent/child/references.
- Before/after states.
- Violated invariant.
- Detection query/version.
- Snapshot/time window.
- Source of truth.
- Confidence and limitations.
- Business impact.
- Owner/remediation.
- Post-repair reconciliation result.

### Sample Evidence Index

~~~yaml
finding_id: DB-INTEGRITY-014
run_id: REL-DB-RECOVERY-02
category: partial_record
entity:
  type: order
  id: order-123
operation_id: op-789
invariant: confirmed_order_requires_items
observed:
  order_status: CONFIRMED
  item_count: 0
age_minutes: 42
source:
  - orders_snapshot
  - order_items_snapshot
  - outbox_events
verdict: FAIL
owner: order-service
~~~

Values are illustrative. Real reports must redact sensitive data and retain only appropriate identifiers.

## 24. Common Pitfalls

**Treating every pending record as a bug.** Asynchronous workflows have legitimate intermediate states. Use state machines and deadlines.

**Checking foreign keys only.** Business relationships can be wrong even when FKs hold. Check tenants, amounts, states, and ownership.

**Using row counts to detect duplicates.** Duplicates and missing rows can cancel out. Reconcile by logical ID and business key.

**Using SELECT then INSERT to prevent duplicates.** Two concurrent requests can both see the key as absent. Use unique constraints/atomic claims.

**Retrying with a new operation ID.** The same intent creates multiple entities. Keep idempotency keys stable.

**Committing offsets before business effects.** Messages can be skipped on crash. Align ACK boundaries properly.

**Writing business data and outbox in separate transactions.** Records can exist without events. Use a transactional outbox.

**Auto-deleting orphans.** Records may be evidence of external side effects. Establish the source of truth and compensation first.

**Running unbounded full scans.** Detectors themselves generate load and impact the database. Use batches, indexes, and query budgets.

**Ignoring soft deletes.** Historical children may be valid. Define semantics for archived parents.

**Omitting a settling window.** Flags mismatches before consumers finish processing. Wait out the deadline before reconciling.

**Repairing data without re-running detectors.** Fails to prove invariants are restored. Reconcile after remediation.

**Testing only the happy path.** Partial states usually emerge between two steps. Inject crashes in every failure window.

## 25. Checklist for Detecting Incomplete, Duplicate, or Broken Records

### Invariants and Models

- [ ] Invariants defined by domain, state, and tenant.
- [ ] Pending/intermediate states have deadlines and owners.
- [ ] Structural and business integrity separated.
- [ ] Parent-child, many-to-many, and cross-service relations documented.
- [ ] Soft-delete/archive semantics defined.
- [ ] Source of truth documented for each entity/field.

### Detectors and Reconciliation

- [ ] Orphan queries include tenant/state/time scopes.
- [ ] Duplicate detection uses business keys/logical operation IDs.
- [ ] Partial workflow detectors check age, owner, and checkpoint.
- [ ] Aggregate invariants such as ledgers/inventory checked.
- [ ] Cross-service reconciliation uses stable IDs.
- [ ] Settling windows and missing-data policies defined.
- [ ] Full and incremental scans enforce query budgets/watermarks.
- [ ] False positives and false negatives evaluated.

### Fault Injection and Recovery

- [ ] Crashes before/after transaction commits.
- [ ] Concurrent duplicate requests.
- [ ] Consumer redelivery and offset/ACK failure windows.
- [ ] Outbox/inbox publish/consume interruptions.
- [ ] External side effect timeouts.
- [ ] Failovers and snapshot restores.
- [ ] Stale updates and event reordering.
- [ ] Remediations include audits, idempotency, and rollback/compensation.
- [ ] Detectors re-run after repairs.
- [ ] Findings record owners, evidence, and residual risks.

Detecting incomplete, duplicate, or broken-relationship records requires understanding business states and invariants before writing detectors. When partial states are distinguished from valid pending states, duplicates are identified by logical identity, relationships are verified at both structural and business levels, and reconciliation runs after crashes/retries/failovers, the system can prove data remains intact or pinpoint exact regions needing recovery. Evidence keyed by operation ID, entity, event, and transaction enables auditable repairs without erasing traces of the incident.
