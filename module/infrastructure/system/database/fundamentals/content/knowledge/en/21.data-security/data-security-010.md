# Distinguishing Data Deletion from Retention Policies and Privacy Compliance

A customer closes their account and asks a store to delete their personal data. The development team runs `DELETE FROM customers`, sees the row disappear from the customers table, and reports completion. Yet the email remains in the mailing system, the delivery address stays in old orders, analytics still holds the customer ID, backups retain the record, and application logs still store the email in plaintext.

Another scenario: operations wants to delete all old invoices to save disk space. However, certain invoices must be retained under accounting, tax, or contractual obligations, while others have passed their retention period and no longer have a valid basis to keep.

These two scenarios show that **deleting a row in a database, complying with retention policies, and fulfilling privacy rights are three related but distinct tasks**. A SQL statement can delete a record from one table without removing data from other systems. Conversely, a personal-data erasure request does not necessarily mean deleting every business record that must be kept under regulations or is needed to defend legitimate interests.

This lesson belongs to the **Data Security** chapter of the `DATABASE_FUNDAMENTALS` module. We will learn how to classify data, define retention periods, distinguish hard delete from soft delete, handle privacy requests, manage legal holds, track derived data and copies, and design an auditable, verifiable deletion workflow.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish physical deletion, logical deletion, anonymization, pseudonymization, and processing restriction.
- Explain why `DELETE` from one table does not prove data has been removed across the entire system.
- Build a retention policy based on purpose, data class, obligations, and deadlines.
- Identify cases requiring retention, cases requiring deletion, and cases under legal hold.
- Describe the workflow for receiving, verifying, evaluating, and executing privacy requests.
- Design schemas and SQL workflows for controlled deletion or anonymization.
- Handle data across replicas, caches, logs, search indices, data warehouses, backups, and third-party systems.
- Explain the limitations of soft delete, tombstones, and cryptographic erasure.
- Design minimal audit trails, authorization, and tests to prove processing is complete.
- Avoid retaining data indefinitely or deleting required records without assessing obligations.

## 2. Three Questions That Must Be Separated

### 2.1. Data Deletion: Where Does the Record Still Exist?

Data deletion is the act of removing data or rendering it inaccessible, unusable, and unlinkable to an individual for a defined goal.

Distinguish the levels:

- Deleting a row from the primary table.
- Deleting related rows and dependent data.
- Deleting copies in caches, search indices, replicas, and integrated systems.
- Deleting or expiring data in backups per policy.
- Anonymizing data so an individual can no longer be identified by reasonable means.
- Revoking access or decryption capability when physical media copies cannot yet be erased immediately.

Not every level happens inside the same SQL transaction.

### 2.2. Data Retention: Is There Still a Reason to Keep It?

A **retention policy** specifies which data is kept, for what purpose, for how long, who may access it, and what happens upon expiration.

Example:

| Data Type | Possible Purpose | Rules to Define |
|---|---|---|
| Account profile | Service delivery, authentication, support | Keep while the account is active and for the period needed after closure. |
| Orders | Contract fulfillment, warranty, dispute handling | Keep for business duration and applicable obligations. |
| Invoices/vouchers | Accounting, tax, auditing | Keep per document type and applicable jurisdiction rules. |
| Security logs | Intrusion detection, incident investigation | Keep long enough to detect/investigate; restrict access. |
| Analytics data | Trend statistics | Keep personal identifiers only if genuinely needed; consider aggregation or anonymization. |
| Temporary session data | Maintaining active sessions | Short TTL, automatic expiration. |

Exact retention periods must be set according to purpose, record category, contracts, and applicable laws. No single number fits every table.

### 2.3. Privacy Rights: What Can an Individual Request?

Privacy rights can include access, transparency about usage, rectification, erasure, restriction of processing, objection, or data portability depending on law and context. Scope, exceptions, and response timelines differ by jurisdiction, data class, and processing basis.

An erasure request must be evaluated:

- Is the requester the data subject or an authorized representative?
- Which data relates to them?
- For what purposes is the data processed?
- Is there a retention obligation or valid basis to keep part of it?
- Can data be deleted, anonymized, restricted, or must an exception be explained?
- Can downstream recipient systems be notified and confirm completion?

**Do not assume every deletion request requires immediate total erasure; nor use "we might need it later" to keep data indefinitely.** Decisions require evaluation, documented basis, and clear deadlines.

## 3. Data Lifecycle and Retention Principles

A typical data lifecycle:

```mermaid
flowchart LR
    A["Collection"] --> B["Usage"]
    B --> C["Controlled storage and sharing"]
    C --> D{"Purpose or obligation remains?"}
    D -->|"Yes"| E["Retain within needed scope"]
    E --> D
    D -->|"No"| F["Delete or anonymize"]
    F --> G["Verify and log outcome"]
```

### 3.1. Minimize Collection from the Start

The easiest way to reduce deletion burden is not to collect unnecessary data:

- Request only fields serving a defined purpose.
- Avoid copying personal data into other tables/logs unnecessarily.
- Use reference IDs instead of emails or phone numbers in technical logs.
- Restrict data fed into analytics and test environments.
- Identify data owners and recipient systems at design time.

Data never collected never needs to be hunted down and deleted later.

### 3.2. Tie Purpose and Deadlines to Data Classes

Do not rely on a lone `created_at` column to infer every record expires after a fixed number of days. Track:

- Data class and sensitivity level.
- Processing purpose.
- Retention basis.
- Retention clock start date.
- Scheduled expiration date.
- Active exceptions.
- Deletion or anonymization workflow.
- Systems and external recipients holding copies.

Deadlines may be measured from creation date, contract end date, account closure date, voucher date, or another policy-defined trigger. The anchor must be explicit.

### 3.3. Retention Schedule

A retention schedule is an operational rule table. Illustrative example:

| Data Class | Retention Trigger | Action After Expiry | Exceptions |
|---|---|---|---|
| Temp sessions | Session expiry time | Auto-delete | Approved incident investigation |
| Abandoned carts | Last activity | Delete or aggregate | Support disputes |
| Account profiles | Account closure date | Delete unneeded fields; retain justified portion | Legal obligations |
| Orders | Completion date | Keep business records for set period; delete/anonymize excess fields | Warranties, disputes |
| Access logs | Log write date | Delete per log lifecycle | Active security incident investigation |
| Analytics data | Ingestion date or reporting period | Aggregate, anonymize, or delete | Justified statistical needs |

The schedule needs an owner, version, effective date, and approval workflow. This illustrates policy structure, not default statutory durations.

## 4. Classifying Data Deletion and Transformation Methods

### 4.1. Hard Delete — Deleting Rows at the Application/Database Layer

Example:

```sql
DELETE FROM customer_sessions
WHERE customer_id = :customer_id;
```

The row disappears from ordinary query results. However, this does not mean old bytes are immediately overwritten on disk or that every copy vanishes.

The DBMS may still record details in WAL/transaction logs, retain old versions for MVCC, log audit events, or stream changes to replicas. Old backups can also still hold the record.

### 4.2. Soft Delete — Marking as Deleted

Example:

```sql
ALTER TABLE customer_profiles
ADD COLUMN deleted_at TIMESTAMP NULL;
```

When a user requests deletion:

```sql
UPDATE customer_profiles
SET deleted_at = CURRENT_TIMESTAMP
WHERE customer_id = :customer_id
  AND deleted_at IS NULL;
```

The application filters `deleted_at IS NULL` when displaying profiles.

Soft delete helps recover from accidental actions, support approval workflows, or preserve business state. Yet data remains inside tables, indices, backups, and can still be exposed by queries missing the filter.

**Soft delete does not by itself satisfy personal-data deletion requirements.** If policy requires data removal, include a final hard-delete/anonymization step and an explicit deadline for the soft-deleted state.

### 4.3. Anonymization

Anonymization transforms data so an individual can no longer be identified by reasonable means in the usage context alongside combinable auxiliary data.

For example, instead of keeping individual customer addresses in reports, the system retains only total order counts by broad region and month.

Sound anonymization must evaluate:

- Can rare attribute combinations re-identify someone?
- Is there any lookup table or reverse join key?
- Could external public data be linked?
- Do overly small groups expose individuals?
- Do data recipients hold extra information unavailable to the publisher?

Replacing an email with a hash does not automatically anonymize data. Emails have a guessable value space; others can hash candidate email lists and match them.

### 4.4. Pseudonymization

Pseudonymization replaces direct identifiers with another identifier, while allowing re-linkage via a separately protected mapping table or auxiliary data.

Example:

```text
customer_id = 101
email = person@example.test

After pseudonymization:
subject_token = "SUBJ-8f31..."
email = [separated or deleted per purpose]
Mapping table token -> customer_id controlled separately
```

Pseudonymization reduces direct identity exposure in analytics/testing, yet the data remains personal data as long as re-linkage is possible. The mapping table requires strict authorization, encryption, auditing, and its own retention limit.

### 4.5. Restrict Processing

In some situations, instead of immediate deletion, an organization must pause certain uses while verifying a request, resolving a dispute, or retaining data under an obligation.

This can be implemented via a restricted-processing flag, flags blocking marketing/profiling, halting feeds to non-essential systems, limiting access strictly to authorized personnel for the exception purpose, and recording start time, rationale, approver, and review date.

Restricting processing does not allow keeping data indefinitely. It requires justification, scope, and a review milestone.

### 4.6. Cryptographic Erasure — Destroying Decryption Keys

If data is encrypted with keys specific to an individual or data group, destroying the key can render remaining ciphertext undecryptable by intended means.

This is sometimes called cryptographic erasure. It is trustworthy only when:

- Data was encrypted from the start using an appropriate key.
- The key was never copied elsewhere.
- Backups, key escrows, caches, and auxiliary systems do not hold usable copies of the key.
- Algorithms and key management meet security standards.
- Key destruction is executed and logged under strict controls.

Destroying a key shared across multiple customers would wipe out data for the whole group. Key destruction does not replace handling metadata, logs, or plaintext exported elsewhere.

## 5. Deleting One Row Does Not Erase Data Across the Entire System

A customer's data can live in many places:

```mermaid
flowchart TD
    A["Customer profile"] --> B["Orders / invoices"]
    A --> C["Addresses / contacts"]
    A --> D["Search index"]
    A --> E["Cache / session"]
    A --> F["Data warehouse / lake"]
    A --> G["Logs / event streams"]
    A --> H["Replicas"]
    A --> I["Backups"]
    A --> J["External providers"]
    K["Deletion / expiry request"] --> L["Coordinate via data inventory"]
    L --> B
    L --> C
    L --> D
    L --> E
    L --> F
    L --> G
    L --> H
    L --> I
    L --> J
```

### 5.1. Table Relationships and Foreign Keys

A customer may be referenced by orders, payments, addresses, and support tickets. Deleting a parent row can be rejected by a foreign key, cascade-delete child rows via `ON DELETE CASCADE`, set foreign keys to `NULL` if schema allows via `SET NULL`, or require custom business logic to keep transaction records while stripping unneeded identifying details.

Never choose `ON DELETE CASCADE` just to make a `DELETE` run easily. Cascading can destroy invoices or histories that must be kept, and can still miss data outside FK constraints.

### 5.2. Caches and Sessions

Caches can hold emails, names, addresses, or tokens after the primary table is deleted. Identify cache keys by customer ID, invalidate or delete related keys, handle distributed caches, set appropriate TTLs as a defense-in-depth layer, and prevent stale caches or replayed events from repopulating deleted data.

TTLs only cap lifespan; they do not prove immediate erasure when a request is accepted.

### 5.3. Search Indices

Search engines normally keep their own document copies. Deleting from the primary database does not automatically delete indexed documents. Issue delete commands by document ID, await confirmation per search engine semantics, and verify search queries no longer return the record.

### 5.4. Event Streams and Consumers

Immutable events may have been published to a broker and stored by multiple consumers. Original events cannot always be removed from the log immediately. You may need to publish delete/tombstone events, notify consumers to delete their copies, track consumer lag and confirm processing, prevent old consumers from recreating deleted data from historical events, and enforce retention on topics/logs and downstream stores.

A tombstone signals that a key was deleted in an event-processing system; it does not automatically erase all copies or externally exported data.

## 6. Retention Policies and Legal Holds

### 6.1. Retention Does Not Mean "Keep as Long as Possible"

Keeping data too long increases breach risk and incident blast radius, storage/backup/index costs, the number of systems to process on erasure requests, difficulty justifying purpose, and the risk of stale data being misused.

The **storage limitation** principle requires keeping personally identifiable data no longer than necessary for valid purposes, unless another valid basis permits or requires retention.

### 6.2. Legal Hold — Pausing Deletion for Obligations or Disputes

A legal hold preserves data relevant to a specific investigation, dispute, audit, or legal obligation.

For example: a customer requests profile deletion, yet an invoice from a transaction is evidence in an unresolved dispute. The organization may need to preserve the relevant portion of the record on an applicable basis while deleting or restricting other unneeded fields.

A legal hold requires:

- Clear data and subject scope.
- Approved reason and legal/policy basis.
- Responsible owner.
- Start date and release trigger.
- Restricted access privileges.
- Periodic review schedule.
- Release workflow resuming deletion once conditions end.

Do not place blanket holds on an entire customer's data when only part of the record is relevant.

### 6.3. Separating Data That Must Be Kept from Unneeded Data

An order may require retaining order ID, date, amount, tax, and voucher details. It does not necessarily require keeping profile avatars, marketing histories, or support notes.

Good design separates account and contact profiles, transaction/voucher records, authentication/security data, and marketing/analytics data.

When a deletion request arrives, only the portion with a valid basis for retention is preserved; the remainder is deleted or anonymized per workflow.

### 6.4. Never Repurpose Retained Data for Unrelated Uses

Keeping a voucher for accounting obligations does not automatically permit using the email or phone number on that voucher for promotional messages. Each processing purpose must be evaluated separately. Restricted data may need flags preventing applications from using it outside the retention purpose.

## 7. Handling Privacy Requests by Workflow

### 7.1. Steps from Intake to Completion

A practical workflow can include:

1. **Intake:** log the request, timestamp, channel, and requested right.
2. **Verify identity/authority:** use proportional verification without over-collecting sensitive documents.
3. **Scope identification:** subject, tenant, accounts, legacy identifiers, systems, and data recipients.
4. **Discovery:** search the data inventory, schemas, ID mappings, logs, and authorized downstream systems.
5. **Assess basis:** determine what must be deleted, what must be kept, legal holds, and exceptions.
6. **Plan:** define operations per system, owners, and deadlines.
7. **Execute:** delete, anonymize, restrict, or preserve per decision.
8. **Verify:** check processed systems and accessible copies.
9. **Notify recipients:** where data was shared, send appropriate requests to processors/recipients per obligations and contracts.
10. **Respond:** explain results, processed scope, retained portions, and reasons at an appropriate level.
11. **Audit:** keep minimal process evidence without creating an unnecessary copy of personal data.
12. **Close request:** only once status and exceptions are recorded; unexpired backups must have scheduled follow-up handling.

### 7.2. Balanced Identity Verification

If verification is too weak, someone else can request deletion of a victim's data. If it demands excessive paperwork, the deletion process itself collects more sensitive data.

Choose verification commensurate with risk and data already held. Avoid asking users to resubmit full ID numbers or documents when less intrusive verification exists.

### 7.3. Outcomes Might Not Be "Delete Everything"

| Status | Meaning |
|---|---|
| `Completed deletion` | Data within erasable scope has been deleted per workflow. |
| `Anonymized` | Data transformed so individuals are no longer identifiable per assessment. |
| `Restricted` | Data temporarily restricted from processing. |
| `Partially retained` | Part retained due to specific basis/obligation; remainder deleted. |
| `On legal hold` | Relevant portion preserved until the hold is lifted. |
| `Rejected/Unable to verify` | Cannot proceed due to insufficient verification or unmet criteria; state reason and recourse per policy. |
| `Pending downstream` | Awaiting confirmation from recipient systems or vendors. |
| `Backup expiry pending` | Immutable backups remain within retention window; safeguards prevent resurrection on restore and expiry date is tracked. |

Never report "fully deleted" if unhandled copies remain or exceptions are undisclosed.

## 8. Data Modeling to Support Retention and Deletion

### 8.1. Storing Metadata About Purpose and Deadlines

Example table managing data-processing requests:

```sql
CREATE TABLE privacy_requests (
    request_id BIGINT PRIMARY KEY,
    subject_ref VARCHAR(128) NOT NULL,
    request_type VARCHAR(30) NOT NULL,
    status VARCHAR(24) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    due_at TIMESTAMP,
    completed_at TIMESTAMP,
    decision_code VARCHAR(40),
    decision_note VARCHAR(500)
);
```

`subject_ref` should be a controlled internal identifier. Never place full emails, ID numbers, or sensitive payloads in audit tables unnecessarily. Restrict access to this table.

### 8.2. Hold and Retention Rule Tables

Conceptual model example:

```sql
CREATE TABLE retention_rules (
    rule_id BIGINT PRIMARY KEY,
    data_class VARCHAR(80) NOT NULL,
    purpose_code VARCHAR(80) NOT NULL,
    retention_days INTEGER,
    action_after_expiry VARCHAR(20) NOT NULL,
    effective_from DATE NOT NULL,
    effective_to DATE
);

CREATE TABLE data_holds (
    hold_id BIGINT PRIMARY KEY,
    subject_ref VARCHAR(128) NOT NULL,
    data_class VARCHAR(80) NOT NULL,
    reason_code VARCHAR(40) NOT NULL,
    approved_by VARCHAR(128) NOT NULL,
    started_at TIMESTAMP NOT NULL,
    review_at TIMESTAMP NOT NULL,
    released_at TIMESTAMP
);
```

This is an illustrative schema, not a complete legal rule engine. In large systems, retention rules may vary by record category, jurisdiction, basis, calculation anchor, exceptions, and policy version. `retention_days` alone cannot represent every case; sometimes `retention_anchor`, `retention_until`, and decision history are needed.

### 8.3. Do Not Let Applications Guess Expiration Dates

Expiration dates should be computed by approved rules and stored or deterministically recalculated in an auditable way. Clarify timezone/calendar conventions, clock start dates, handling renewed or modified data, whether legal holds pause the clock, whether new rules apply retroactively, and which system is authoritative.

Do not let every microservice hardcode a different number of days.

## 9. Controlled SQL Data Deletion

### 9.1. Plan Before Deleting

Before running DML:

- Confirm the exact subject and tenant.
- List all related tables.
- Check foreign keys and cascades.
- Check legal holds/retention.
- Identify data to preserve or anonymize.
- Estimate expected affected row counts.
- Have backups/recovery aligned with procedures.
- Execute in batches if volume is large.

### 9.2. Verify Scope with SELECT

```sql
SELECT customer_id, status, created_at
FROM customer_profiles
WHERE customer_id = :customer_id;
```

Count and verify related records:

```sql
SELECT COUNT(*)
FROM orders
WHERE customer_id = :customer_id;
```

This is only a scope check. In concurrent write environments, data can change between `SELECT` and `DELETE`. Use appropriate transactions, locks, or conditions so the final operation matches the decision.

### 9.3. Transactions and Explicit Conditions

Conceptual example:

```sql
BEGIN;

-- Mark request approved in the orchestration table.
UPDATE privacy_requests
SET status = 'PROCESSING'
WHERE request_id = :request_id
  AND status = 'APPROVED';

-- Proceed only when exactly one request transitions state.
-- Verify legal holds and determined scope.
-- Delete or anonymize tables in the same transaction
-- if they reside in the same DBMS and transaction boundary.

COMMIT;
```

Do not use this example as a generic script to delete all data. Design ordering and scope for your real schema. If an operation fails, roll back transactional changes; external systems are handled via separate workflows.

### 9.4. Batch Deletion

On very large tables, a single delete can generate huge transaction logs/WAL, hold locks too long, spike replication lag, and degrade workloads. Delete in batches with progress checkpoints:

```sql
DELETE FROM expired_sessions
WHERE session_id IN (
    SELECT session_id
    FROM expired_sessions
    WHERE expires_at < :cutoff
    ORDER BY expires_at
    FETCH FIRST 500 ROWS ONLY
);
```

Row-limiting syntax inside subqueries varies by DBMS; this illustrates the concept. Batches require stable conditions and proper indices, short transactions, saved progress, not missing rows arriving mid-run, monitoring logs/locks/replication lag, and verifying results.

Do not pick a fixed batch size without benchmarking on real data and infrastructure.

## 10. Soft Delete Must Be Governed as a State, Not a Final Outcome

### 10.1. Questions to Answer

If the schema uses `deleted_at`, define who may mark deleted, how long recovery is permitted, after how long hard delete or anonymization runs, which queries exclude deleted rows by default, whether unique constraints include deleted rows, how related data is handled, how long backups are retained, and whether soft-deleted data may be used for analytics/marketing.

### 10.2. Unique Constraints and Soft Delete

Suppose email must be unique among active profiles. A plain unique constraint on `email` can block recreating an account after an old row is soft-deleted. Some DBMSs support filtered/partial unique indices:

```sql
-- PostgreSQL: only non-deleted profile emails must be unique.
CREATE UNIQUE INDEX uq_active_customer_email
ON customer_profiles (email)
WHERE deleted_at IS NULL;
```

Other DBMSs have different syntax/capabilities. Also account for email changes, reuse, and the risk of restoring old accounts.

### 10.3. Avoid "Deleting" While Still Letting Every Query Read

A view or repository filtering deleted rows by default reduces application bugs, yet does not replace authorization. Users with direct access to base tables can bypass views. Apply DBMS privileges, row-level security, or proper controls if soft-deleted data is sensitive.

## 11. Deleting and Anonymizing Derived Data

### 11.1. Data Warehouses and Lakes

Data may be copied to analytics stores via ETL/ELT. When a subject requests deletion, know which source records were ingested, which dimension/fact tables hold identifiers, which snapshots and materialized views need refreshing, which data marts or exports were distributed, and whether test datasets hold copies of real data.

If reports need only aggregate numbers, properly anonymized totals can be retained. Row-level data still containing identifiers or re-linkable attributes must be handled per policy.

### 11.2. Materialized Views and Extracts

Deleting from source tables does not automatically update every extract. Refresh, rebuild, or issue deletes to derived tables. For exported CSV/Parquet files, maintain an inventory of storage locations, recipients, retention, and deletion workflows.

### 11.3. Training Data, Models, and Inference Artifacts

If data was fed into analytics or ML models, deleting source rows does not automatically remove learned influence or derived features. Organizations need policies for data sources, dataset snapshots, feature stores, and retraining/deletion workflows where applicable.

Never promise to "erase an individual from every model" with a single SQL query. Evaluate system types, lineage traceability, technical methods, and applicable obligations.

## 12. Backups, WAL, and Immutable Copies

### 12.1. Why Backups May Still Contain Deleted Data

Backups are point-in-time snapshots taken before a deletion request. After deleting in the active database, older backups still retain that data until they expire or age out under the retention schedule.

This is not necessarily a failure if backups are properly governed with strict access controls, valid recovery-only purpose, and explicit expiration dates. Yet backups must never be omitted when assessing the full data lifecycle.

### 12.2. Risk of Data "Resurrecting" After Restore

1. Customer requests deletion.
2. Primary database deletes data.
3. One month later, the system restores an old backup.
4. Customer record reappears.
5. Application resumes using the data normally.

Design so restores do not accidentally revive legitimately deleted data. Use a separate, protected **deletion ledger / tombstone** retained longer per policy; after restore, replay completed deletions before reopening the service.

### 12.3. Deletion Ledger and Post-Restore Replay

A deletion ledger can store internal identifiers/tokens, scope, completion timestamp, policy version, and sync state. Avoid storing original personal data in the ledger itself.

```sql
CREATE TABLE deletion_ledger (
    deletion_id BIGINT PRIMARY KEY,
    subject_token VARCHAR(128) NOT NULL,
    scope_code VARCHAR(80) NOT NULL,
    completed_at TIMESTAMP NOT NULL,
    policy_version VARCHAR(40) NOT NULL
);
```

The ledger must be protected against unauthorized tampering and have an appropriate retention limit. If the token can still link to an individual, the ledger itself may be personal/sensitive data; do not treat it as automatically anonymous.

### 12.4. Immutable Backups and Expiration Deadlines

Immutable backups may not allow row-by-row deletion inside a backup archive. In that case, restrict access and usage scope, document backup expiration dates, forbid using backups as production data outside recovery workflows, apply the deletion ledger before reopening service after restore, avoid extending retention indefinitely, and take fresh backups excluding deleted data where tooling/policy allows.

Be transparent about backups still inside their retention window rather than claiming instant physical erasure.

## 13. Replicas, CDC, and Integrated Systems

### 13.1. Replicas

Deletes propagate via replication logs. Know whether replicas are synchronous or asynchronous, replication lag, and when changes apply. If replicas serve reads, reports, or failover, confirm data is processed before marking completion per defined criteria.

### 13.2. Change Data Capture (CDC)

CDC streams database changes to brokers, search engines, or warehouses. A `DELETE` operation must be represented and handled downstream:

- Identify a stable record key.
- Emit a delete event/tombstone.
- Consumers apply deletes idempotently.
- Monitor lag, retries, and poison-message errors.
- Ensure replays do not recreate deleted records.

If a consumer replays an old snapshot after receiving a delete event, data can reappear. Use versions, sequence numbers, or long-enough tombstone retention to block stale events.

### 13.3. Processors and Data Recipients

Where data is shared with vendors, document roles, contracts, target systems, purposes, and how deletion/restriction requests are sent. Vendor APIs do not always support instant deletion; track request status, confirmations, exceptions, and response deadlines.

## 14. Logs, Audits, and Sensitive Data

### 14.1. Auditing Should Not Become a Second Data Warehouse

Keep evidence of who approved and which workflow ran without copying all personal data into audit logs.

A minimal audit event can include request ID, minimized internal subject ID/token, data scope, action (`delete`, `anonymize`, `restrict`, `retain`), decision/policy code, timestamp, system and executing user/role, status/check outcome, and error code on failure.

Do not log emails, ID numbers, full request texts, or sensitive payloads unnecessarily. Audit logs require access control, integrity protection, and their own retention period.

### 14.2. Role-Based Authorization

- Support staff can intake requests without deleting arbitrary data themselves.
- Privacy/data governance determines scope and exception decisions per authority.
- DBAs/platform engineers execute approved technical actions.
- Auditors can inspect evidence without reading all raw source data.
- Service accounts hold only privileges required for their specific task.

Do not use one shared admin account for all steps. Separate approval authority from execution privileges in high-risk systems.

### 14.3. Data in Logs and Telemetry

Avoid logging direct identifiers directly into URLs, SQL traces, exception messages, analytics events, and application logs. Where present, include them in the inventory, enforce retention, and handle them in deletion workflows. Do not assume technical logs are exempt from obligations merely because they are not business tables.

## 15. Automating Retention and Scheduled Deletion

### 15.1. Scheduled Deletion

A periodic job can identify expired records:

```sql
SELECT session_id, expires_at
FROM customer_sessions
WHERE expires_at < CURRENT_TIMESTAMP
ORDER BY expires_at
FETCH FIRST 1000 ROWS ONLY;
```

After verifying scope, the job deletes in batches and records progress. Row-limiting syntax depends on DBMS.

### 15.2. Idempotency and Resumability

Retention jobs can run repeatedly. Design so deleting the same record twice causes no severe business error, processes only genuinely expired data, respects legal holds at execution time, checkpoints to resume after crashes, rate-limits and caps batch size, never deletes the wrong tenant/partition, and logs selected/deleted/skipped/failed row counts.

Verify holds right before deletion inside the same transaction or appropriate synchronization mechanism to avoid races between placing a hold and running a retention job.

### 15.3. Partitioning and Dropping Partitions

For huge log/event tables, time-based partitioning lets you drop expired ranges via partition operations rather than row-by-row `DELETE`. However, a partition can contain data for multiple subjects; you cannot drop an entire partition if part of it must still be kept. Indices, foreign keys, backups, replicas, and DDL semantics vary by DBMS. Verify policies and metrics before executing.

Partitioning is a lifecycle-management tool; it does not by itself solve selective per-individual deletion requests.

## 16. Safety During Large-Scale Deletion

Data deletion can be hard to reverse. Workflows need:

1. Verified, approved request.
2. Exact scope/tenant and data class.
3. Retention and legal hold check immediately before execution.
4. Estimated row count and log/storage impact.
5. Batch, retry, and checkpoint plan.
6. Monitoring of locks, replication lag, and disk space.
7. Recovery plan in case of accidental deletion.
8. Verification across downstream systems.
9. Completion evidence and documented exceptions.
10. Review confirming deletion did not break business record integrity.

With large DML statements, overly long transactions generate excessive WAL/transaction logs, hold locks, and cause replica lag. Controlled batch deletion is usually easier to operate. Yet batching must not break consistency; track progress and handle mid-run failures.

Never run `DELETE` based on a stale `SELECT` if data changes concurrently. Use proper conditions, locking, and affected-row checks.

## 17. Testing and Proving Proper Execution

### 17.1. Testing Against the Data Inventory

For a test subject, list every place data may exist: primary database and related tables, replicas/read replicas, caches/session stores, search indices, event brokers and consumer stores, data warehouses/lakes and materialized views, logs/telemetry, file exports/object storage, processors/vendors, and backups/archives.

Each system has its own state, handling method, and verification criteria.

### 17.2. Key Test Cases

| ID | Scenario | Outcome to Prove |
|---|---|---|
| D01 | Valid deletion request, no hold | Data within scope is deleted/anonymized. |
| D02 | Part of record must be kept | Justified portion is kept separately; excess is deleted. |
| D03 | Active legal hold | Data under hold is not deleted by retention jobs. |
| D04 | Hold released | Data without remaining basis re-enters deletion workflow. |
| D05 | Soft delete | Application queries hide data; scheduled hard delete/anonymization exists. |
| D06 | Hard delete with FKs | No unintended orphan/related rows left or required vouchers wiped. |
| D07 | Cache/search index | Data no longer returned after processing and sync. |
| D08 | CDC/event replay | Old events do not revive deleted data. |
| D09 | Old backup restore | Deletion ledger applied before opening service. |
| D10 | Repeated retention job | No duplicate side effects or out-of-scope deletions. |
| D11 | Concurrent hold during delete job | Hold is honored at execution time. |
| D12 | Unconfirmed vendor | Request remains pending/escalated, not falsely reported complete. |
| D13 | Audit log | Minimal evidence exists without storing extra unnecessary PII. |
| D14 | Anonymization | Tested against re-identification via auxiliary data and small groups. |
| D15 | Job fails between batches | Can resume safely, knowing exactly what was processed. |

### 17.3. Post-Deletion Reconciliation

Do not just run `SELECT` on the profiles table. Verify linked identifiers disappeared or were properly transformed, no active records remain in search/cache, downstream consumers processed delete events, reports no longer contain identifying data, unexpired backups are tracked with anti-resurrection controls, legal holds/exceptions are applied properly, and audit records do not leak deleted data.

### 17.4. Evidence Does Not Mean Keeping the Data

Completion evidence can be the request ID, scope, per-system status, timestamp, policy version, and check results. Avoid storing a copy of deleted data just to "prove it was deleted"; that creates extra risk and contradicts privacy goals.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming `DELETE` on one table deletes system-wide | Data remains in caches, logs, replicas, warehouses, or vendors. | Use a data inventory and multi-system workflows. |
| Using soft delete and reporting data deleted | Data persists and remains accessible. | Enforce hard-delete/anonymization deadlines and access controls. |
| Keeping all data indefinitely "just in case" | Increases risk, cost, and violates storage limitation. | Retention schedule by purpose and basis. |
| Deleting entire records despite voucher retention rules | Loses required records, breaks procedures, or harms disputes. | Separate required portions from unneeded personal data. |
| Using `ON DELETE CASCADE` without evaluation | Accidentally deletes orders, vouchers, or required histories. | Analyze FKs and cascade behavior first. |
| Treating email hashes as anonymized | Vulnerable to reversal via candidate email lists. | Assess re-identification; use proper techniques and separate keys. |
| Ignoring backups | Data stays in old backups. | Backup retention, access control, and post-restore deletion replay. |
| Restoring backups without applying deletion ledger | Deleted data resurrects. | Run deletion-replay workflow before opening service. |
| Ignoring event streams/CDC | Consumers can recreate data. | Tombstones, versioning, deduplication, and consumer verification. |
| Storing raw emails/IDs in audit logs | Audit log becomes a hard-to-erase PII copy. | Record tokens, scope, actions, and minimal outcomes. |
| Retention jobs not checking legal holds | Deletes data under preservation duty. | Check holds at exact deletion execution time. |
| Batch deleting without checkpoints | Mid-run failure obscures what was processed. | Persist progress and design idempotently. |
| Reporting "complete" while vendors are pending | Response misrepresents real status. | Track recipient confirmations and document exceptions. |
| Repurposing legally retained data for marketing | Misuses data outside authorized purpose. | Separate retention bases and permissions by purpose. |

## 19. Decision Workflow: Delete, Retain, Anonymize, or Restrict?

When receiving a request or running a retention job, follow this sequence:

1. Identify subject, data class, and purpose.
2. Verify request and scope.
3. Locate data in inventory and mappings.
4. Check retention deadlines and basis for continued processing.
5. Check legal holds/disputes.
6. If no retention basis remains: delete or anonymize per defined criteria.
7. If only part must be retained: separate that part, restrict privileges and purpose; delete the rest.
8. If usage must pause: apply time-bound restriction.
9. Notify recipient systems and processors.
10. Verify backups, replicas, caches, search, and downstream per policy.
11. Record minimal audit evidence and respond truthfully.
12. Schedule follow-up for exceptions or unexpired backups.

```mermaid
flowchart TD
    A["Receive request / retention due"] --> B["Verify subject, scope, and purpose"]
    B --> C["Locate data and check inventory"]
    C --> D{"Basis to keep remains?"}
    D -->|"No"| E["Delete or anonymize"]
    D -->|"Yes, partial only"| F["Separate retained part and delete excess"]
    D -->|"Active hold / dispute"| G["Preserve, restrict access, schedule review"]
    D -->|"Under verification"| H["Restrict processing as needed"]
    E --> I["Sync across systems and copies"]
    F --> I
    G --> J["Release hold when eligible"]
    J --> E
    H --> K["Complete verification"]
    K --> D
    I --> L["Reconcile and record minimal audit"]
    L --> M["Respond and close request"]
```

This is a technical decision framework. Determining legal bases, statutory periods, and exceptions must be performed by authorized personnel under organizational policy and applicable law.

## 20. Scenario Exercises

**Scenario 1 — Deleting an Account Profile.** A customer closes their account and requests deletion. The `customers` table row was deleted, yet invoices still keep email and address. Can you report that all data has been deleted?

**Hint:** Not yet. Determine which parts of invoices must be retained, which identifying fields can be deleted/anonymized, and check remaining systems. Report only the exact completed scope and exceptions.

**Scenario 2 — Soft Delete.** An application sets `deleted_at`, hiding profiles from screens. Policy requires deleting data after expiration. What step is missing?

**Hint:** Schedule hard deletion or anonymization, handle indices/caches/backups/downstream, and verify. Soft delete is only an intermediate state.

**Scenario 3 — Legal Hold.** An invoice belongs to a disputed record. The customer demands deleting the entire account. Should the invoice be deleted immediately?

**Hint:** Assess hold basis and scope. Relevant voucher portions may be retained as needed with restricted access/purpose while other unneeded data is deleted.

**Scenario 4 — Analytics Data.** A data warehouse keeps only hashed emails and small regions. The team claims the data is anonymized. Is there enough basis for that claim?

**Hint:** Not yet. Email hashes can be guessed; small regions combined with other attributes can re-identify individuals. Assess auxiliary data, small groups, and linkability.

**Scenario 5 — Restoring Backups.** After deleting a customer, the system restores last week's backup. The customer record reappears. What design prevents this?

**Hint:** An independently stored deletion ledger/tombstone replayed after restore before reopening the service. Retain and protect the ledger long enough.

**Scenario 6 — ON DELETE CASCADE.** A developer adds cascade from `customers` to `orders` to make deletion requests easier. What is the risk?

**Hint:** Can delete vouchers or histories that must be retained. Separate account data from transaction records and evaluate FKs/retention first.

**Scenario 7 — Stale Cache.** The database returns 0 rows after `DELETE`, yet the API still displays the customer's name. What could be the cause?

**Hint:** Caches, search indices, read replicas, or CDNs still hold the data. Check each location, invalidate, and await confirmation per criteria.

**Scenario 8 — Event Replay.** A consumer receives a delete event and deletes the record. Next day, the consumer replays an old snapshot and recreates the record. What mechanism is needed?

**Hint:** Version/sequence numbers, long-lived tombstones, idempotency, and rules rejecting events older than the deletion state.

**Scenario 9 — Retention Job and Hold.** A job selected 1,000 expired rows. Before `DELETE`, one record is placed under legal hold. How do you avoid accidental deletion?

**Hint:** Check holds at execution time inside the transaction or appropriate locking mechanism, not only when building the batch list.

**Scenario 10 — Audit Log.** A team wants to save full emails, addresses, and request copies to prove requests were processed. Should they?

**Hint:** Not by default. Log minimal request ID, scope, action, policy version, timestamp, actor, and outcome. Personal-data copies introduce extra risk.

**Scenario 11 — Cryptographic Erasure.** Multiple customers share one encryption key. Is destroying that key to delete one customer safe?

**Hint:** No, it would destroy data for every customer sharing that key. Using this approach requires per-subject key granularity, backup/escrow controls, and key-destruction workflows from the outset.

**Scenario 12 — Unresponsive Vendor.** Internal databases finished deleting, yet an external processor has not confirmed. Should the request be closed as fully complete?

**Hint:** No. Record pending status, follow up/escalate, and report accurate scope. Never claim a recipient deleted data without evidence.

**Scenario 13 — Batch Deletion.** An events table has hundreds of millions of expired rows. Deleting in one huge transaction spikes WAL and replica lag. How can this be improved?

**Hint:** Small checkpointed batches, expiration indices, rate limiting, and monitoring; consider time-based partitioning if no unexpired data shares the partition to drop.

**Scenario 14 — Retaining Invoices vs. Marketing.** An organization must keep transaction vouchers, yet the customer withdrew marketing consent. Can emails on invoices still be used for marketing?

**Hint:** Never infer marketing permission from voucher-retention obligations. Separate retention purpose from marketing purpose; block marketing flows per consent state.

**Scenario 15 — Deleting from Analytics Models.** Personal data was aggregated into monthly reports. Can you delete source rows and claim all influence vanished?

**Hint:** Not immediately. Assess whether reports can still identify individuals, whether small cells exist, or if auxiliary data enables linkage. If genuinely anonymized, aggregates can be retained per policy; if still identifiable, remediate further.

## Summary

**Data deletion is a technical action; retention and privacy compliance are decisions about purpose, basis, deadlines, and processing scope.** `DELETE` from one table does not prove data vanished from caches, replicas, logs, event streams, warehouses, backups, or vendors. Soft delete is not synonymous with deletion either.

A sound workflow starts from a data inventory and retention schedule, verifies requests, evaluates obligations and legal holds, and decides whether to delete, anonymize, restrict, or partially retain. Next, handle copies and recipient systems, prevent resurrection after restore, verify results, and record minimal audit evidence.

Designing schemas, privileges, and workflows up front enables controlled deletion. **Collect minimally, retain only for valid periods, restrict purpose, delete when no basis remains, and report completion status truthfully.** That is how data security, business integrity, and privacy come together in a database system.
