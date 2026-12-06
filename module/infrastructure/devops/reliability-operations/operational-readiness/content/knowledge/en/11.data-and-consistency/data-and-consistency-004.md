# Establishing Data Constraints and Divergence Detection Mechanisms

A service can return HTTP 200, have all pods healthy, and show zero dashboard errors while its underlying data is still wrong. For example, an order may be recorded twice, inventory counts may go negative, a payment transaction may settle without updating the order status, or an emitted event may go unprocessed by the receiving system. These defects might not crash the application immediately, yet they cause business discrepancies, hinder reconciliation, and erode user trust.

To be ready for production operations, teams must define **data rules that must always hold true**, place constraints at appropriate layers, and establish mechanisms to detect when actual state drifts from those rules. Constraints prevent invalid data from being written; checks and reconciliation detect discrepancies that already occurred or emerged across multiple systems.

## 1. Start from Business Invariants

An **invariant** is a condition that must always hold true for data state or a business workflow. Invariants must be expressed specifically enough to be verified via logic, queries, or metrics.

Example for an ordering system:

- Every order has a unique identifier.
- Order total equals the sum of line items plus tax and fees per defined rules.
- Order quantity must be greater than 0.
- One payment transaction must not be applied twice for the same logical operation.
- An order transitions to `PAID` status only upon a valid payment result per workflow rules.
- A line item must reference an existing order.
- Inventory quantity must not be negative if the business model disallows backorders.

Not all rules share the same scope. Some apply to a single column, row, or table; some span multiple tables in the same transaction; and others involve multiple services and can only be checked via asynchronous reconciliation.

### Classifying Invariants

| Scope | Example | Typical control mechanisms |
|---|---|---|
| Single value | Quantity greater than 0, email in accepted format | Data types, NOT NULL, CHECK, and input validation |
| Uniqueness | Order ID or idempotency key cannot duplicate | PRIMARY KEY, UNIQUE, or unique indexes |
| Relational | Line item must belong to an existing order | FOREIGN KEY or corresponding reference checks |
| Multi-field in one row | End date is not earlier than start date | CHECK constraints or domain validation |
| Multi-row / multi-table | Total allocation does not exceed limit, non-negative balance | Transactions, locking, conditional updates, or appropriate data modeling |
| Multi-service | Payment, order, and reconciliation must converge to compatible states | Idempotency, event handling, sagas, reconciliation |
| Time-based | Events must be processed within freshness bounds | Timestamps, lag metrics, alerts, and periodic checks |

Invariants must be confirmed by the business owner. Engineering teams should not infer critical rules solely from current table structures; legacy schemas may reflect wrong assumptions or omit edge cases.

## 2. Translating Invariants into Data Constraints

Data constraints are conditions enforced when creating or modifying data. The closer a constraint sits to where data is stored, the harder it is for another caller to bypass. API validation remains necessary to return clear error messages, but it must not be the sole defense for critical invariants.

### Data Type and Value-Domain Constraints

Choose data types that accurately express meaning and precision:

- Use integer types for counts; avoid binary floating-point types for currency when decimal precision is required.
- Specify precision and scale for monetary values, rates, and measurements.
- Use datetime types with explicit timezone conventions for points in time; distinguish calendar dates from timestamps.
- Bound string lengths and valid domains for status values.
- Avoid storing multiple unrelated data types in a single column without explicit discriminator rules.

Appropriate data types eliminate certain invalid states right at the storage layer. However, type checks cannot replace business rules. For instance, `-1` is a valid integer by type yet invalid for item quantity.

### NOT NULL and DEFAULT

`NOT NULL` requires a column to hold a value. It fits mandatory attributes, though you must distinguish "unknown," "not applicable," and default values. Never use empty strings, zero, or dummy dates as substitutes for missing data if they carry distinct business meanings.

`DEFAULT` supplies a value when a write statement omits that column. Defaults must reflect business rules and not mask callers omitting required data. When changing a default, evaluate its impact on both old and new application versions writing concurrently.

### PRIMARY KEY and UNIQUE

A primary key uniquely identifies a record. A unique constraint or unique index ensures a value or combination of values does not duplicate according to DBMS rules.

Illustrative example:

```sql
CREATE TABLE orders (
    order_id       BIGINT PRIMARY KEY,
    external_ref   VARCHAR(100) NOT NULL UNIQUE,
    customer_id    BIGINT NOT NULL,
    total_amount   DECIMAL(18, 2) NOT NULL,
    status         VARCHAR(20) NOT NULL,
    created_at     TIMESTAMP NOT NULL
);
```

Unique constraints are vital defenses against concurrent requests. Checking first with `SELECT` and then running `INSERT` is insufficient to prevent duplicates, as two transactions can both read "does not exist" before either writes. Enforce database constraints and handle conflict errors in the application.

Note that `NULL` handling in unique constraints varies across DBMS engines. If uniqueness is required even when values may be absent, explicitly design required columns, partial/filtered unique indexes, or platform-supported equivalents.

### CHECK Constraints

CHECK constraints restrict value domains or relationships between columns within a row. Example:

```sql
ALTER TABLE order_items
    ADD CONSTRAINT chk_order_items_quantity_positive
    CHECK (quantity > 0);

ALTER TABLE orders
    ADD CONSTRAINT chk_orders_total_nonnegative
    CHECK (total_amount >= 0);
```

CHECK is generally suited for rules evaluable on the current row. Do not rely on CHECK to inspect other tables or multi-row aggregates unless the DBMS explicitly guarantees those semantics. For cross-table rules, use foreign keys, transactions, triggers, or logic evaluated for correctness and operational safety.

In many SQL engines, a CHECK expression evaluating to `UNKNOWN` when a column is `NULL` is still accepted. If a field is both required and constrained, combine `NOT NULL` with `CHECK`; do not assume CHECK rejects `NULL` values on its own.

### FOREIGN KEY and Referential Integrity

Foreign keys ensure referenced values point to an existing row in the parent table. For example, `order_items.order_id` must reference a valid order.

When designing delete/update behavior, explicitly choose:

- `RESTRICT`/`NO ACTION`: prevent deleting a parent record while child references exist, per DBMS semantics.
- `CASCADE`: automatically propagate deletes or updates to child records; convenient, but can create a large blast radius.
- `SET NULL` or equivalent: clear the link while retaining child records, appropriate only when the relationship is optional.

Do not pick cascade merely to simplify migrations or cleanup. For transactional data and audit histories, physical deletion may be inappropriate; soft deletes or retention policies may be required.

### Constraints Outside the Database

Some rules involving multiple rows, multiple services, or external data belong in the business layer, transactions, workflows, or reconciliation processes. Clearly document which layer provides primary enforcement, which performs supplemental checks, and what happens when two layers disagree.

## 3. Placing Validation at the Right Layer

Multi-layered validation catches errors early and protects data across different write paths.

| Layer | Responsibility | Example |
|---|---|---|
| Client/UI | Guide users to enter valid input | Warn that quantity must be greater than 0 |
| API boundary | Validate types, formats, permissions, and request limits | Reject payloads missing fields or with malformed formats |
| Domain/application | Enforce business rules and valid state transitions | Disallow cancelling a completed order per policy |
| Database | Protect structural invariants and integrity | PK, UNIQUE, FK, NOT NULL, CHECK |
| Integration/event consumer | Validate schema, version, idempotency, and event source | Skip already-processed events or route malformed messages to DLQ |
| Reconciliation | Detect discrepancies across records or systems | Reconcile payment transactions against orders |

Client validation improves user experience but can be bypassed. API validation protects the boundary but can be bypassed by jobs, scripts, or other services. Domain logic expresses business rules; database constraints protect data under multiple writers or race conditions. Reconciliation detects defects that preventive layers did not catch.

Do not duplicate the same rule across multiple places with divergent interpretations. If a rule is enforced in both application and database, maintain a single canonical definition and tests confirming both layers agree.

## 4. Ensuring Integrity Under Concurrent Writes

Many data discrepancies occur when two or more requests read and update the same state concurrently. Code that behaves properly in isolation can fail under concurrency.

### Race Conditions and Lost Updates

Suppose inventory has one unit left. Two requests both read `available_quantity = 1`, both decide to permit the order, and both write their result. Without an atomic condition, the system could create two orders for one unit.

Conditional updates keep checking and decrementing inventory in a single atomic statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = :product_id
  AND available_quantity >= 1;
```

The application checks the affected row count. If it is 0, either insufficient stock remains or the record does not exist. Place this statement within an appropriate transaction alongside order creation and handle commit outcomes properly.

### Transactions and ACID

Transactions group operations that must succeed or fail together. ACID describes these properties:

- **Atomicity:** changes in the transaction commit together or roll back per DBMS semantics.
- **Consistency:** the transaction moves data from one valid state to another valid state per enforced invariants.
- **Isolation:** concurrent transactions are isolated per the selected level.
- **Durability:** committed data is stored durably per system guarantees.

Transactions only protect the scope they cover. A database transaction does not automatically encompass HTTP calls to a payment provider or message publishing to a broker. Multi-system workflows require workflow orchestration, outbox, sagas, and reconciliation.

### Isolation Levels

Isolation levels permit or prevent anomalies such as dirty reads, non-repeatable reads, phantom reads, and lost updates depending on the DBMS. Identically named isolation levels do not guarantee identical implementations across every engine.

Teams must:

- Select isolation levels based on invariants and access patterns.
- Understand which anomalies the chosen level still permits.
- Use constraints, locks, or conditional updates where critical conditions must be guarded.
- Test concurrent transactions, not just sequential execution.
- Monitor deadlocks, lock waits, serialization failures, and transaction retries.

### Optimistic and Pessimistic Locking

- **Optimistic locking:** uses a version or update timestamp to detect whether a record changed since it was read. Updates succeed only if the version remains as expected.
- **Pessimistic locking:** locks a record or resource for the transaction duration to block conflicting operations per database semantics.

Optimistic locking fits low-contention workloads where callers can re-read or retry. Pessimistic locking helps when critical operations must be serialized, though holding locks long increases contention and deadlock risk. Never hold transactions/locks while waiting on external services.

## 5. Idempotency to Prevent Duplicate Writes

**Idempotency** means executing the same logical operation multiple times yields a net result equivalent to executing it once, within a defined scope and retention window.

Idempotency is critical when clients retry after timeouts, message brokers redeliver messages, or consumers restart after performing a side effect before acknowledging the message.

A typical implementation pattern includes:

1. Client generates a stable idempotency key for a business operation.
2. Server persists the key with principal, operation type, status, and result.
3. A unique constraint prevents parallel requests with the same key from creating multiple execution records.
4. If the key is already completed, return the stored result.
5. If the key is still processing, wait or return an in-progress status per the API contract.
6. If the same key arrives with a different payload, reject or handle per explicit rules; never silently return old results for different content.
7. Maintain a retention policy defining how long keys remain protected and when they may be purged.

Do not retain idempotency keys indefinitely or purge them too early. Retention must exceed client retry and reconciliation windows while balancing storage capacity and audit requirements.

## 6. Maintaining Consistency Between Databases and Message Brokers

A common bug occurs when an application commits to the database successfully but fails to publish the event, or publishes the event while the database transaction rolls back. Downstream systems then hold state inconsistent with the source.

### Transactional Outbox

Transactional outbox writes business changes and the event record in the same database transaction. A separate publisher reads the outbox and sends events to the broker after commit.

```mermaid
flowchart LR
    A[Business request] --> B[Database transaction]
    B --> C[(Business tables)]
    B --> D[(Outbox table)]
    D --> E[Outbox publisher]
    E --> F[Message broker]
    F --> G[Consumer]
    G --> H[(Consumer database)]
```

Outbox eliminates the gap between committing business data and recording the intent to publish an event, though the publisher may emit duplicates if it crashes after broker receipt but before marking the outbox sent. Thus, consumers still need idempotency or inbox/deduplication.

### Consumer Inbox and Deduplication

Consumers can record processed message IDs in the same transaction as business updates. Upon receiving the same message ID again, the consumer recognizes the duplicate and skips applying side effects again. Ensure a unique key and a transaction spanning both the processed marker and business data changes.

### Never Assume End-to-End Exactly-Once by Default

Brokers may provide delivery or transactional semantics within narrow bounds, yet a chain of database, broker, consumer, and external APIs typically requires idempotency and reconciliation to achieve desired business outcomes. Explicitly specify at-most-once, at-least-once, or exact step-level semantics instead of claiming "exactly once" for the whole system without proof.

### Event Ordering and Versioning

If event ordering matters, define ordering by aggregate/key, partitioning, sequence numbers, or versions. Consumers must recognize late-arriving stale events, duplicates, and gaps. Never assume global ordering when a broker only guarantees ordering within a partition or narrower scope.

## 7. Detecting Divergence Through Checks and Reconciliation

Constraints prevent defects at write time, but do not eliminate all divergence. Data can be altered by manual edits, migration bugs, application defects, integration failures, event replays, or operational actions. Periodic and event-driven checks are required.

### Structural Integrity Checks

- Find orphan records lacking a corresponding parent.
- Find duplicate business keys.
- Find out-of-domain values, such as negative quantities or unsupported statuses.
- Find missing required fields.
- Verify cross-column relationships, such as non-negative totals or end times occurring after start times.

Even when database constraints exist, verification queries remain useful for catching legacy records, data imported prior to adding constraints, or discrepancies from external systems.

### Aggregate and Control-Total Reconciliation

Reconciliation compares two datasets or two independent views to detect discrepancies. Comparisons can include:

- Daily order counts between Order Service and reporting systems.
- Recorded payment totals against successful transactions from the payment provider.
- Emitted message counts against consumer-processed counts.
- Inventory totals before and after inbound, outbound, and reservation movements.
- Opening balance + credits - debits versus closing balance.

Never compare grand totals alone. Opposing errors can cancel out and leave totals matching. For critical data, reconcile by identifier, status, time window, tenant, or transaction group, then drill down to specific records.

### Record-Level Reconciliation and Checksums

Checksums or hashes can detect differences between data copies when identical canonicalization is applied. Define which fields are included, sort order, encoding, null semantics, and snapshot timing. Hashes only indicate two sets differ; they do not explain which record is wrong or which side is authoritative.

For large datasets, partition by shard, date, or key range to narrow down divergence zones. For financial or transactional data, still reconcile by business logic and state rather than relying solely on aggregate checksums.

### Freshness and Lag

A copy may be accurate in content yet too old. Monitor data age, replication lag, consumer lag, time from event emission to processing, and synchronization latency. Define freshness SLIs per business needs—for example, 99% of events reflected within 2 minutes.

When lag breaches thresholds, know which data is affected, which consumers are slow, how long the backlog will take to drain, and whether retention expiry risks losing messages.

## 8. Designing Divergence Detection Mechanisms

A divergence detection program needs clear rules, cadence, scope, thresholds, owners, and post-detection actions.

### Check Types

| Check type | Typical cadence | Example signals |
|---|---|---|
| Constraint violation | At write time | Unusual spike in UNIQUE/FK/CHECK violations |
| Domain invariant | Per request or transaction | Invalid transaction, negative balance, illegal state transition |
| Duplicate detection | Event-driven and scheduled jobs | Same idempotency key or external transaction ID appearing multiple times |
| Referential integrity scan | Scheduled or post-migration/import | Child records without parent records |
| Reconciliation | Hourly/daily/business cycle | Totals, quantities, or states mismatching between two systems |
| Freshness/lag | Near real time | Replication lag, oldest message age, event processing delay |
| Audit/change detection | Event-driven | Data changes outside pipelines or standard workflows |
| Restore/data verification | Per drill schedule | Restored backups failing invariants or checksums |

Checking too frequently can overload the database; checking too rarely leaves discrepancies undetected for too long. Use incremental scans, read replicas, time partitioning, or sampling for diagnostic checks, while ensuring critical invariants retain full verification methods as required.

### Check Results Must Be Stateful

Each execution should store:

- Rule ID and check logic version.
- Data scope, watermark, or snapshot timestamp.
- Start/end times, records checked, and error count.
- Record identifiers or divergence groups, with controls for sensitive data.
- Severity, owner, and remediation status.
- Remediation evidence, re-reconciliation, and verification results.

Do not merely emit a "mismatch count" metric and clear the alert on the next run. Retain history to know when divergence began, whether it recurs, and whether fixes worked.

## 9. Classifying Divergence Severity and Response

Not all discrepancies carry equal impact. Classify by business consequence:

- **Critical:** risks financial loss, duplicate transaction recording, incorrect access rights, data loss, or legal non-compliance. Halt spread, trigger the incident process, and escalate immediately.
- **High:** significantly impacts business flows or large record volumes, though containable and recoverable.
- **Medium:** narrow-scope divergence with a safe fix path that has not corrupted core transactions.
- **Low:** low-impact data quality issues or issues affecting only auxiliary reports.

Specific severity levels must align with organizational policy and data criticality. A small mismatch in a financial ledger can be more severe than many missing records in rebuildable analytics data.

### Divergence Handling Workflow

1. **Confirm:** check the rule, scope, timing, and potential false positives.
2. **Contain:** identify affected source systems, consumers, tenants, partitions, and time ranges.
3. **Prevent spread:** pause jobs/replays or restrict write paths risking further divergence if necessary.
4. **Preserve evidence:** capture logs, event IDs, audit records, snapshots, and related transactions.
5. **Determine authoritative source:** rely on ownership and business rules rather than arbitrarily picking the newer record.
6. **Plan remediation:** execute controlled fixes with idempotency, review, and before/after verification.
7. **Re-reconcile:** re-run checks over the affected scope and verify related invariants.
8. **Follow up:** open action items, identify root causes, and add guardrails to prevent recurrence.

Never automatically overwrite one side simply because it is generally considered the source of truth. For financial data, transaction status, or audited records, follow a traceable adjustment procedure instead of direct edits or deletions.

## 10. Managing Schema Changes and Safe Migrations

Data constraints are often added or tightened as services evolve. Migrations can fail if legacy data violates the new constraint or older application versions still write under old rules.

A safe process typically includes:

1. **Survey existing data:** query for records violating the planned constraint.
2. **Prepare data cleanup:** determine authoritative source, fix method, owner, and impact; never blindly discard poorly understood data.
3. **Deploy compatible code:** update applications to write according to new rules while remaining compatible with the old schema if needed.
4. **Add constraints per engine capabilities:** use unvalidated states or online/concurrent index creation where supported and appropriate.
5. **Validate data:** confirm zero violating records remain and enforce the constraint fully.
6. **Remove legacy paths:** drop compatibility logic or old columns only after all writers/consumers have migrated.
7. **Observe post-migration:** monitor constraint errors, latency, locks, replication lag, and application errors.

Implementation details depend on the DBMS. Some DDL statements lock tables or generate heavy load; verify locking, transaction behavior, runtime duration, and cancellation paths. Never assume migrations can be safely rolled back after new data has been written.

### Expand-and-Contract

When schema changes impact multiple application versions, apply an expand-and-contract strategy:

1. Expand the schema to support both old and new read/write paths.
2. Deploy compatible code, dual-writing or reading with planned fallbacks.
3. Backfill data and verify results.
4. Switch all consumers to the new structure.
5. Confirm no accesses remain to old columns/formats.
6. Remove the old structure in a separate controlled change.

Backfills require checkpoints, resumability, throttling, and idempotency checks. Re-running a job must not duplicate records or overwrite newer data.

## 11. Protecting Data in Asynchronous Workflows

Message brokers and workers introduce scenarios absent from synchronous request-response flows:

- Messages can be delivered multiple times.
- Consumers can crash after committing data but before acknowledging.
- Events can arrive out of order or late.
- Retries can build backlogs or repeat side effects.
- Dead-letter queues can accumulate critical forgotten messages.

To maintain correctness:

- Use stable event IDs or business keys.
- Persist processed markers within the same transaction as business updates.
- Check sequence/version numbers to ignore stale events or detect gaps.
- Use bounded retries, backoff, and owned dead-letter queues.
- Establish controlled replay workflows safe for re-execution.
- Reconcile producer, broker, and consumer state by business identifier.

A DLQ is not an indefinite parking lot nobody monitors. Provide dashboards for message count and age, threshold alerts, triage workflows, payload/consumer fixes, and policies to replay or discard.

## 12. Data Observability and Alerting

Dashboards and alerts should treat data quality as an operational property. Useful metrics include:

- Constraint error counts and rates by type, table, or endpoint.
- Duplicate rates by idempotency key or business identifier.
- Counts of orphan records, missing references, and invalid states.
- Control-total, monetary sum, quantity, and balance variances.
- Replication lag, consumer lag, oldest message age, and freshness SLIs.
- Transaction rollback, deadlock, serialization failure, and retry counts.
- Backfill/reconciliation job duration, failure rates, and records needing attention.
- Out-of-band data modification counts and anomalous audit events.

Alerts must tie to impact and action. For instance, `reconciliation mismatch > 0` suits a financial ledger, while an analytics pipeline might trigger on percentage or age thresholds. Do not apply identical thresholds across all tables.

For metrics tagged by tenant or record ID, control cardinality and sensitive data exposure. Never place emails, account numbers, tokens, or personal information in metric labels. Use controlled internal IDs or group aggregations.

## 13. Example: Detecting Divergence Between Orders and Payments

An Order Service writes an order and emits `OrderCreated`. Payment Service processes payment and emits `PaymentSucceeded`. Due to a network glitch, Payment Service committed the successful transaction, yet the result event never reached Order Service. The order remains in `PENDING_PAYMENT`.

The system employs these mechanisms:

1. Payment Service saves the transaction and outbox event in one transaction.
2. The outbox publisher sends the event; if resent, the consumer recognizes the processed event ID.
3. Order Service transitions state only upon valid results and verifies order/payment references.
4. A periodic reconciliation job identifies paid transactions whose orders remain pending past deadline.
5. Dashboards track mismatch counts, mismatch ages, and auto-convergence rates.
6. Runbooks specify how to query the provider, inspect events/outbox, and fix status via audited operations.

When the job detects a mismatch, it does not automatically create a new payment transaction. It verifies status with the designated authoritative source, then triggers a compensating event or routes to manual handling per workflow. After remediation, it re-reconciles and stores evidence.

## 14. Using Constraints and Reconciliation in Operational Readiness Review

In ORR, the team must prove data is protected at write points and discrepancies can be detected and resolved safely.

Review questions:

- What are the critical business invariants and which owners confirmed them?
- At which layer is each invariant enforced: database, domain logic, transaction, or reconciliation?
- Do PK, UNIQUE, FK, NOT NULL, CHECK, and data types accurately reflect data rules?
- Do all write paths—APIs, workers, batches, imports, and admin tools—follow the same rules?
- Have race conditions, concurrent updates, isolation, locking, and idempotency been tested?
- Are databases and brokers at risk of state divergence; are outbox/inbox or equivalent patterns designed?
- Does reconciliation have scope, cadence, authoritative sources, thresholds, and owners?
- Are discrepancies classified, alerted, contained, and fixed with audit trails?
- Do migrations and backfills have checkpoints, legacy-data surveys, resumability, and recovery plans?
- Is there test evidence for duplicate events, replays, transaction conflicts, failovers, and data restores?

Evidence should include data dictionaries, invariant catalogs, schema/constraint migrations, concurrency tests, idempotency tests, outbox/inbox designs, reconciliation queries/reports, dashboards, alerts, runbooks, audit logs, and restore results. Document environment, schema version, timestamp, data scope, and testing limitations.

A service should not be considered ready if critical data lacks an owner, transactions can be recorded twice, cross-system discrepancies go undetected, or controlled remediation is missing. Blocker severity depends on criticality, legal obligations, and organizational risk appetite.

## 15. Common Pitfalls

- **Validating only on the frontend:** APIs, workers, or other scripts can bypass those rules.
- **Checking existence before inserting:** concurrent requests can still create duplicates; atomic constraints are required.
- **Using CHECK to validate multiple tables:** database semantics may not guarantee this; use appropriate mechanisms.
- **Omitting foreign keys for flexibility:** produces orphan records and increases reconciliation cost.
- **Believing transactions cover external APIs:** database transactions do not automatically roll back side effects at providers.
- **Assuming messages are delivered exactly once:** consumers can receive duplicates; idempotency and deduplication are needed.
- **Claiming end-to-end exactly-once:** semantics usually apply only narrowly; full flows still require reconciliation.
- **Comparing total sums alone:** opposing discrepancies can cancel out; drill down by transaction.
- **Auto-fixing data based on the newest record:** a newer timestamp is not always the authoritative source.
- **Adding constraints without surveying legacy data:** migrations can fail or hold prolonged table locks.
- **Assuming a DLQ solves message errors:** messages can sit there indefinitely without an owner and workflow.
- **Running reconciliation without storing history:** prevents knowing when drift started or whether it recurs.

## 16. Pre-Go-Live Checklist for Constraints and Divergence Detection

1. Have critical business invariants been confirmed by owners and expressed testably?
2. Are data types, NOT NULL, DEFAULT, PK, UNIQUE, FK, and CHECK appropriate?
3. Do all write paths enforce consistent validation at boundary, domain, and database layers?
4. Have concurrent writes, lost updates, deadlocks, and isolation anomalies been tested?
5. Do operations with side effects have idempotency keys, deduplication, and appropriate retention?
6. Do databases and message brokers use outbox/inbox or equivalent consistency mechanisms?
7. Do consumers safely handle duplicates, out-of-order delivery, retries, DLQs, and replays?
8. Is reconciliation in place for critical data flows with clear authoritative sources and owners?
9. Do dashboards/alerts monitor constraint violations, mismatches, freshness, lag, and backlogs?
10. Are confirmation, containment, remediation, and re-reconciliation workflows audited?
11. Have migrations/backfills surveyed legacy data and included checkpoints, resumability, and throttling?
12. Is there test evidence for concurrency, duplicates, event replays, restores, and reconciliation?
13. Do residual data risks have owners, deadlines, and authorized risk acceptance?

Establishing data constraints and divergence detection enables teams to block invalid states at write time while spotting failures arising across transactions and systems. When invariants have owners, constraints sit at the right layers, reconciliation is traceable, and fix procedures are audited, ORR has a solid basis to assess data correctness before moving a service into production.
