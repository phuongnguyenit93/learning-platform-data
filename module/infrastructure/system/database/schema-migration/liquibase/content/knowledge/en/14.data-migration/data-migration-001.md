# Distinguishing Schema Changes, Reference Data, and Business Data

## 1. Objectives and Context

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase is used to manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. The curriculum also covers verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson belongs to the **Data Migration** chapter and answers a critical question: **even though they are all database changes, why do adding a new column, inserting status lookup entries, and fixing active order data require three different deployment policies?**

These three types of work often appear in the same release, yet they differ in **source of truth, ownership, environment dependency, data-loss risk, and rollback capability**. Confusing them can lead to non-reproducible migrations, repeated data seeding, overwriting customer data, or upgrading the database before the application is compatible.

After this lesson, you should be able to:

- Distinguish **schema migrations**, **reference data**, and **business/operational data**.
- Choose the appropriate change type for a Liquibase changeset and identify when a separate data migration job is needed.
- Explain why **inserting canonical data**, **backfilling existing data**, and **seeding fake test data** are not the same kind of operation.
- Design migration ordering, preconditions, data verification, ownership, rollbacks, and multi-phase deployment strategies.
- Evaluate the impact on **DATABASECHANGELOG**, checksums, deployment environments, and Spring Boot/CI/CD.

## 2. Three Change Categories and Classification Questions

### 2.1. Schema Changes: What Can the Database Store and How Does It Protect Data?

A **schema** is the structure and rules of the database: tables, columns, data types, primary keys, foreign keys, unique constraints, CHECK constraints, indexes, views, and related objects.

Examples:

- Creating the **purchase_order** table.
- Adding the **payment_status_code** column.
- Modifying a column's data type, adding a foreign key, or adding a CHECK constraint.
- Creating an index to support queries.
- Renaming a column or splitting one table into two tables.

Schema changes typically belong to the **engineering and database administration teams**, are reviewed alongside application code, and are applied in version order. However, just because an operation is DDL does not mean it is safe: DROP COLUMN can cause data loss, and changing a type can fail conversion or hold long table locks.

### 2.2. Reference Data: Canonical Values So the System Shares the Same Concepts

**Reference data** is the set of values used to classify, control, or interpret business data, typically with **stable codes**, relatively small volume, and a managed lifecycle.

Examples:

- Order status codes: NEW, PAID, CANCELLED.
- Transaction type codes: PURCHASE, REFUND.
- Supported payment method codes: BANK_TRANSFER, CARD.
- Internal classification codes used by a rule engine.

This set of values may be stored in lookup tables and referenced by business tables via foreign keys. It is **not necessarily immutable forever**: the business can add a status or update a status's meaning, but every change must be reviewed because it can impact the application, reporting, and historical data.

**Key indicator:** the values are managed as part of the product contract, must exist for the application to function properly, and may need to be synchronized across environments.

### 2.3. Business Data: Facts Generated During Operations

**Business data** is state created or updated by users, business workflows, transactions, or integrated systems. Examples:

- Orders, invoices, payments, and balances.
- Customers, shipping addresses, and change history.
- Inventory quantities and refund transactions.
- Approval histories and business event logs.

Business data usually has high volume, changes continuously, differs across environments, and is subject to **privacy, audit, and accuracy** constraints.

This data should not be treated as a fixed seed set to be re-run from Git. When transforming business data, you must clearly define **transformation rules, record scope, safety conditions, retry strategy, recovery capability, and the person responsible for verifying the results**.

## 3. Practical Comparison Table

| Criterion | Schema | Reference Data | Business Data |
|---|---|---|---|
| Examples | Tables, columns, keys, indexes | Statuses, standard transaction types | Orders, payments, customers |
| Nature | Defines structure and invariants | Shared lookup/code catalog | Operational events and live state |
| Typical ownership | Engineering team, DBA | Product/business and engineering teams | Business systems and data owners |
| Cross-environment differences | Should be intentional and controlled | Usually identical for required canonical codes | Usually differs significantly |
| Scale | Number of schema objects | Usually small to medium | Can be very large |
| Deployment method | DDL in changesets | Controlled insert/update/delete, loadData if appropriate | Dedicated backfill/transform, possibly batch jobs |
| Can it be re-run arbitrarily? | No, depends on history | No without an idempotency and versioning strategy | No; risks overwriting or duplicating data |
| Rollback | Reverse DDL if feasible | Must check references from business data | Often difficult or impossible to fully undo |
| Acceptance criteria | Correct structure, constraints, indexes | Correct codes, no duplicates, complete canonical entries | Correct row counts, values, reconciliation, integrity |

**Important:** data category is not determined solely by which table it resides in. An **app_settings** table containing user-configured values may be **business data or operational configuration** rather than reference data, even if it has few rows. Conversely, a large table containing code lists managed by external standards may still be reference data, though it needs a dedicated update mechanism if it changes frequently.

## 4. Classify by Decision Authority, Not Just Row Count

Answer these five questions when preparing a migration:

1. **Who is the source of truth?** Git/changelog, a business system, users, or an external catalog source?
2. **Must values be identical across all environments?** Does the code NEW have the same meaning in staging and production?
3. **Is overwriting the current state allowed?** If production already has different values, should we halt, update, or preserve them?
4. **What is the recovery method?** Can it be reversed with DDL/DELETE, or does it require backups and reconciliation?
5. **Who approves the transformation rules?** Are technical reviewers sufficient, or must data/business owners sign off?

Consider a **country_code** table: if it is synchronized from an international standard and the application is read-only on it, it may be reference data. However, if operations staff can freely customize display names and priority ordering per customer, those customized fields behave like business data. You should separate **canonical codes** from **customized values** in the design, or at least apply different update policies.

Do not run a blanket DELETE followed by re-INSERT on an entire lookup table if it is referenced by business data and may contain valid user-created edits.

## 5. Tooling Boundary: Liquibase Manages Changes, Not All ETL

Liquibase uses **changesets** inside a **changelog** to apply ordered changes and record history. Common change types include:

- **createTable, addColumn, modifyDataType, addForeignKeyConstraint, createIndex**: typically used for schema changes.
- **insert, update, delete**: can be used to add reference data or perform limited-scope data transformations.
- **loadData, loadUpdateData**: support loading structured data from files when compatible with the Liquibase version/DBMS capabilities and deployment rules.
- **sql, sqlFile**: execute custom SQL when structured change types cannot express the requirement.

Liquibase fits well when **change rules can be versioned and controlled during deployment**. However, when business data spans hundreds of millions of rows, involves complex transformations, requires streaming, checkpointing, cross-system transfers, or near-zero downtime, stuffing all processing into a massive SQL changeset is risky.

In such cases, a dedicated **ETL/backfill job**—with versioned code, retry capability, and progress tracking—is usually more suitable. The changelog can still manage the **pre/post schema steps** and preconditions for system state transitions, while the data job handles large-scale business processing.

## 6. Order Data Architecture Illustration

Suppose the system initially stores order status as a free-form string:

~~~text
purchase_order
├── id                  BIGINT, primary key
├── status_text         VARCHAR(50)
├── total_amount        DECIMAL(18,2)
└── created_at          TIMESTAMP
~~~

Existing data may contain **New**, **NEW**, **Paid**, **PAID**, **Cancelled**, or typos. The goal is to migrate to:

~~~text
order_status             (reference data)
├── code                VARCHAR(20), primary key
└── display_name        VARCHAR(100)

purchase_order           (business data)
├── id                  BIGINT, primary key
├── status_text         VARCHAR(50)      # old column, kept temporarily
├── status_code         VARCHAR(20)      # new column
├── total_amount        DECIMAL(18,2)
└── created_at          TIMESTAMP
~~~

After backfilling and switching the application, you can add a foreign key from **purchase_order.status_code** to **order_status.code**, add NOT NULL if data and business rules allow, and finally drop status_text.

Within the same feature, there are **three types of changes**:

- **Schema:** create the order_status table, add the status_code column, add the FK, and later drop the old column.
- **Reference:** create canonical codes NEW, PAID, CANCELLED along with display names.
- **Business:** normalize millions of existing status_text values into status_code without losing the meaning of any order.

Separating them makes it possible to design deployment ordering, control rollbacks, and verify each stage.

## 7. Schema Changes: Prefer Describing Structure with Change Types

Example of creating a lookup table using YAML:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-001-create-order-status
      author: data-team
      changes:
        - createTable:
            tableName: order_status
            columns:
              - column:
                  name: code
                  type: VARCHAR(20)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: order_status
~~~

**Key points:**

- The table itself belongs to the **schema**, whereas the rows inside it are **reference data**.
- Creating the table and loading data should be in **separate changesets** for easier review and error handling.
- If a rollback drops the table after business rows already reference it, DROP TABLE may be rejected or destroy data if cascading options are used. A sample rollback only reverses the DDL in intent; it must be verified against actual database state.
- In multi-DBMS systems, the SQL generated by Liquibase depends on the driver and DBMS. Always run **update-sql** to review before executing.

Never directly modify an already-executed changeset to add a column or constraint. Add a new changeset instead; this keeps the upgrade history consistent with provisioning a fresh database.

## 8. Reference Data: Stable Codes, Controlled Updates

After creating the order_status table, you can insert canonical data in another changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-002-seed-order-status
      author: data-team
      changes:
        - insert:
            tableName: order_status
            columns:
              - column:
                  name: code
                  value: NEW
              - column:
                  name: display_name
                  value: New order
        - insert:
            tableName: order_status
            columns:
              - column:
                  name: code
                  value: PAID
              - column:
                  name: display_name
                  value: Paid
        - insert:
            tableName: order_status
            columns:
              - column:
                  name: code
                  value: CANCELLED
              - column:
                  name: display_name
                  value: Cancelled
      rollback:
        - delete:
            tableName: order_status
            where: "code IN ('NEW', 'PAID', 'CANCELLED')"
~~~

This example is **self-contained**: it does not rely on external CSV files. The codes NEW, PAID, and CANCELLED are **stable business keys**; avoid auto-increment numeric IDs if external consumers depend on identical codes across all environments.

### Reference Code Governance Policy

1. **Identifiers should not be reused with a different meaning.** If PAID means payment completed, never repurpose PAID to mean "goods delivered".
2. **Changing a display name does not require changing the code.** You can use a separate update changeset to change display_name without updating every order.
3. **Never delete codes that are still referenced** while business data uses them; consider an active/is_available column to prevent new selections.
4. **Canonical data must have an owner and review process.** If another team is permitted to add dynamic codes in production, do not seed in a way that wipes out their data.
5. **A DELETE rollback is only safe when no business data references the code.** A foreign key can block deletion, which is usually better than breaking order history.

### Should You Use loadData or loadUpdateData?

When a catalog has many rows, **loadData** from CSV can be convenient. **loadUpdateData** can support syncing by a declared primaryKey according to your Liquibase version's behavior, but you must clearly understand how the tool handles inserts/updates, key matching, and rollbacks.

Do not treat loadUpdateData as a "sync everything to match this file" button if the table contains user-owned data. Updates or deletions of absent rows must be explicitly designed, never assumed safe. CSV files must also be versioned, packaged with the changelog, and checked for encoding, data types, NULLs, and delimiters.

## 9. Business Data: Rule-Based Transformation, Not Re-Seeding

Converting the statuses of existing orders is a **business data migration**. The goal is not to delete everything and re-INSERT, because those orders carry real history, references, ownership, and balances.

An initial transformation rule set might look like:

| Old status_text | New status_code | Condition |
|---|---|---|
| New, NEW | NEW | Accept if semantically equivalent |
| Paid, PAID | PAID | Verify corresponding payment event |
| Cancelled, CANCELLED | CANCELLED | Verify cancellation policy |
| null or unknown string | Undetermined | Halt for investigation; do not default to NEW |

**Never automatically map unrecognized values to NEW**, as doing so could turn a paid order into an unpaid one.

### Inspect Input Data Before Transforming

Example for PostgreSQL or a DBMS supporting equivalent syntax:

~~~sql
SELECT status_text, COUNT(*) AS total
FROM purchase_order
GROUP BY status_text
ORDER BY total DESC;
~~~

Before backfilling, align the mapping list with business owners and define how to handle NULLs, anomalous values, and manually corrected records.

## 10. Conditional and Re-Runnable Backfill Example

Suppose an earlier schema changeset added **purchase_order.status_code** and the reference codes already exist. A data change can use SQL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-003-backfill-order-status
      author: data-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: purchase_order
        - columnExists:
            tableName: purchase_order
            columnName: status_code
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM purchase_order
              WHERE status_text IS NULL
                 OR UPPER(TRIM(status_text)) NOT IN
                    ('NEW', 'PAID', 'CANCELLED')
      changes:
        - sql:
            sql: >
              UPDATE purchase_order
              SET status_code = CASE UPPER(TRIM(status_text))
                  WHEN 'NEW' THEN 'NEW'
                  WHEN 'PAID' THEN 'PAID'
                  WHEN 'CANCELLED' THEN 'CANCELLED'
                END
              WHERE status_code IS NULL
~~~

**Explanation and limitations:**

- The precondition halts if legacy data contains values not present in the mapping table. This is a conservative check to avoid losing meaning.
- The **WHERE status_code IS NULL** condition avoids overwriting rows already migrated or properly updated during rollout.
- The DBMS is restricted via **dbms: postgresql**; check SQL syntax and relationships with changesets targeting other DBMSs.
- This example **does not declare an automatic rollback**: no business data reversal is assumed safe. To revert, you need a dedicated plan and a reliable data source to determine the values to restore.
- This example is only appropriate for **datasets small enough or deployment windows permissive enough** to run a single UPDATE. For large tables undergoing continuous writes, design batching, checkpointing, and incremental synchronization.

Because no rollback is defined in this SQL changeset, **do not assume Liquibase's rollback command can automatically restore pre-backfill business state**. If the project must support reverting, separately design and test a strategy for storing old values, reconciling, restoring, or applying a forward fix.

### Idempotency Does Not Mean Arbitrary Re-Execution

An UPDATE with **WHERE status_code IS NULL** can reduce harm on retries, but true **idempotency** depends on the full transformation rules, concurrent application writes, and selection criteria. Test repeatedly on the same dataset; do not infer complete safety from a single WHERE clause.

Moreover, normal Liquibase changesets **do not automatically re-run** once recorded in DATABASECHANGELOG. Idempotent design is still essential when handling partial failures, standalone backfill jobs, or controlled recovery operations.

## 11. Why Separate Schema Migration, Seeding, and Backfilling?

A clear dependency chain:

~~~mermaid
flowchart TD
    A["1. Create order_status table"] --> B["2. Seed NEW/PAID/CANCELLED codes"]
    B --> C["3. Add nullable status_code column"]
    C --> D["4. Backfill business data"]
    D --> E["5. Reconcile and verify data"]
    E --> F["6. Add FK and NOT NULL when ready"]
    F --> G["7. Switch application to new column"]
    G --> H["8. Drop old column after compatibility phase"]
~~~

This sequence is **an implementation design**, not an immutable formula. For live systems, you may need to deploy application code supporting **dual-read/dual-write** before or after backfilling; clarify how orders created during the transition are kept in sync.

Separating these steps allows you to:

- Review SQL and results piece by piece.
- Set preconditions and acceptance checks tailored to each change type.
- Recover from errors before adding high-impact constraints.
- Estimate runtime and database locks.
- Easily move large-scale backfills into a standalone job.
- Keep changeset history and responsibility boundaries clear.

**Do not** bundle table creation, canonical code loading, migrating millions of orders, and dropping the old column into one giant changeset. When the final step fails, what remains committed can depend on the DBMS and be very hard to recover.

## 12. Expand–Migrate–Contract for Business Data

For systems running multiple application versions concurrently, the **expand–migrate–contract** pattern is usually safer than an all-at-once cutover.

### Expand Phase: Add Compatible Structures

- Create the reference table and canonical data.
- Add the **nullable** status_code column if the existing table already has data.
- Add appropriate indexes if genuinely needed.
- Deploy application code that understands both the old and new columns, or uses a clear synchronous write mechanism.

### Migrate Phase: Transform and Reconcile Data

- Measure existing row counts and value distributions.
- Run the backfill according to approved mappings.
- Synchronize new data generated during the backfill.
- Inspect unmigrated or mismapped rows.
- Declare completion only when concrete acceptance criteria are met.

### Contract Phase: Tighten Rules and Remove Legacy Structures

- Add the FK to the order_status table.
- Add NOT NULL once data and application satisfy the requirement.
- Stop using status_text across all application versions and integration jobs.
- Create a separate changeset to drop status_text in a later release.
- Prepare a recovery plan in case legacy systems still depend on the original column.

**The hardest part is usually concurrent writes**, not the ADD COLUMN SQL. If a backfill scans rows up to a cutoff while older app instances keep writing to status_text, you need a way not to miss changes occurring after that cutoff.

## 13. Large-Scale Backfills: Batching, Checkpointing, and Reconciliation

A full-table UPDATE in one long transaction can cause locks, inflate WAL/redo logs, hold resources for too long, and slow down the system. For large datasets, design a batch job with these requirements:

1. **Deterministic scope:** primary key or ID ranges, time windows, or stable partitions.
2. **Checkpointing:** record which batches completed, how many rows succeeded/failed, and specific errors.
3. **Idempotency:** re-running the same batch does not alter already-correct records or duplicate rows.
4. **No overwriting newer data:** check version/timestamp or only update rows still in the legacy state per the rules.
5. **Load throttling:** batch size, concurrency level, pause between batches, and circuit-breaker thresholds when the database is overloaded.
6. **Observability:** monitor duration, locks, remaining unmigrated rows, mapping errors, and referential integrity.
7. **Safe stop points:** define when it is safe to pause or roll back the transformation logic.

Example **diagnostic** query after backfill:

~~~sql
SELECT COUNT(*) AS pending_rows
FROM purchase_order
WHERE status_code IS NULL;
~~~

A query to check mapping discrepancies:

~~~sql
SELECT COUNT(*) AS inconsistent_rows
FROM purchase_order
WHERE status_code IS NOT NULL
  AND status_text IS NOT NULL
  AND UPPER(TRIM(status_text)) <> status_code;
~~~

These two queries are only valid if the mapping rule is direct normalization as in the example. If there are special cases, aliases, historical statuses, or multiple target codes, reconciliation criteria must be based on **approved business rules**, not mere string comparison.

When deploying across multiple environments or running backfills at different times, record **source row counts, target row counts, unprocessed counts, and exception counts** for each run.

## 14. Reference Data Is Not Sample Data or Secret Config

Three distinct groups are often lumped together as "seed" data, yet they require different management policies.

| Group | Examples | Recommended Policy |
|---|---|---|
| Required reference data | NEW, PAID, CANCELLED | Version and deploy consistently; define owner and stable codes |
| Sample data for testing | Fake customers, fake orders | Restrict to local/test via workflow or appropriate contexts; never run in production |
| Environment-specific config | Endpoints, bucket names, target schemas | Supply via deployment config; do not hard-code if environments differ |
| Secrets | DB passwords, API keys | Retrieve from secret store; never put in changelogs or CSVs |
| Real business data | Actual orders and payments | Protect, reconcile, and transform per data policies |

You can use Liquibase **contexts/labels** to select changesets intended only for sample data, but test the filter expression thoroughly in your pipeline. Never use ambiguous defaults that could accidentally load test data into production. If you need sample data for integration tests, prefer isolated environments or dedicated fixtures managed by the test harness.

## 15. Preconditions: Verify Assumptions, Do Not Hide Bad Data

Preconditions halt a migration when tables/columns are missing, the DBMS does not match, or data fails validation. For business data changes, **HALT** is usually the safest choice when data violates transformation rules.

Checking table existence and absence of unknown codes can use **tableExists** together with **sqlCheck** as shown in the backfill section. However:

- **WARN** still allows the changeset to run; do not use it when invalid data could be corrupted.
- **CONTINUE** leaves the changeset pending for later; only appropriate if the change can genuinely be deferred and later changesets do not depend on it.
- **MARK_RAN** records the changeset as executed without running it. Never use it to skip an incomplete backfill.
- **onError** must be handled separately from **onFail**; a failing validation query does not prove the data is safe.

A **COUNT(*) = 0** check before an UPDATE can become stale if the application keeps writing data. Preconditions do not create an absolute lock between the check step and the update step; plan for concurrency and transactions accordingly.

## 16. Transactions, Checksums, and Deployment History

### 16.1. Transactions Per Changeset, Not Per Release

By default, Liquibase runs **each changeset in its own transaction** when supported by the DBMS; the **runInTransaction** attribute can adjust this behavior. Never assume a series of changesets or an entire changelog shares a single transaction.

Some DDL statements on certain DBMSs trigger an implicit commit or do not roll back as expected. Very large DML statements can create long transactions. For backfills, choose transaction boundaries based on real data volume and the DBMS.

**Do not set runInTransaction to false just to fix a slow migration.** Doing so can leave data partially processed while the changeset is not recorded as successfully executed.

### 16.2. DATABASECHANGELOG

Liquibase records executed changeset history in **DATABASECHANGELOG**. Each changeset is identified by **id, author, and changelog path** (or logicalFilePath). Checksum verification helps detect certain modifications to already-deployed changeset contents.

Implications:

- Never edit an already-executed changeset just to change reference codes or backfill logic.
- If business state needs further changes, write a new changeset.
- Never use **clear-checksums** to mask history edits.
- Never treat an EXECUTED changeset status as proof that all business invariants hold; perform post-migration data verification.
- If a non-transactional migration fails mid-way, inspect actual database state and history before retrying.

### 16.3. DATABASECHANGELOGLOCK

**DATABASECHANGELOGLOCK** is used by Liquibase to coordinate its own schema update processes. It does not prevent users or other services from continuing to write business data during a backfill, nor does it replace a data synchronization strategy during rolling deployments.

## 17. Rollback: Three Categories Require Three Mindsets

| Change Category | What Rollback Can Do | What Must Be Checked |
|---|---|---|
| Schema | Drop tables/columns or reverse constraints | Will data be lost, or will FKs, indexes, or older apps break? |
| Reference | Delete or restore updated codes/labels | Has business data referenced the new codes yet? Will it break FKs? |
| Business | Restore old values from an authoritative source, reconciliation table, or backup | Are prior values known accurately, have new transactions occurred, and is overwriting allowed? |

For example, a changeset adding the PAID code can be rolled back with a DELETE by code; however, once millions of orders reference PAID, deleting that code is no longer safe. Similarly, rolling back a new column can wipe out new data the application has already written to it.

In many business data migrations, a **forward fix** (adding a corrective migration) is safer than "reverting everything", because real transactions created after deployment cannot simply be erased.

Distinguish clearly between:

- **Transaction rollback:** undoing uncommitted work within a single transaction when supported by the database.
- **Liquibase rollback:** running the undo operations for applied changesets back to a deployment target.
- **Business recovery:** returning live data to a valid state while preserving transaction integrity; may require backups, original events, and independent reconciliation.

A successful DDL rollback **does not mean** business data has been completely restored.

## 18. Fresh Database Provisioning and Upgrading Existing Databases Are Two Separate Tests

To verify that migrations are reproducible, test both paths:

### Path A: Fresh Database

- Run the entire changelog from the initial point in order.
- Confirm tables, columns, keys, indexes, and canonical reference data are created.
- Verify there is no dependency on business data from another environment.
- Do not automatically load personal data, real customer information, or secrets.
- Verify reference tables contain the right codes and labels.

### Path B: Database with History and Data

- Create a clone or test environment from an older version with an accurate **DATABASECHANGELOG**.
- Populate business data reflecting both normal cases and edge cases.
- Run the upgrade, backfill, and constraint changesets.
- Verify no legacy data was lost, no valid changes were overwritten, and row counts did not spike unexpectedly.
- Re-run the workflow according to its designed mechanism and reconcile the results.

Testing only on a fresh database typically **misses** legacy data migration issues, because an empty database has no malformed records or concurrent writes. Testing only on an existing database can overlook dependencies required to bootstrap a brand-new system from scratch.

## 19. Spring Boot and CI/CD: Defining Responsibility Boundaries

A Spring Boot configuration using Liquibase might look like:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

If the application runs multiple instances or multiple versions during a rolling deployment, agree on who is allowed to execute migrations. A common, easier-to-control option is a **dedicated CI/CD job** that applies the changelog and reconciles data before new application versions start using the new structures.

Typical verification sequence once the DB and changelog are configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

Where:

- **validate:** catches issues Liquibase can detect before execution.
- **status:** inspects pending changesets.
- **update-sql:** reviews the planned SQL, especially DML that could affect many rows.
- **update:** applies migrations based on conditions and current history.
- **history:** checks recorded Liquibase history.

**These commands do not automatically validate business rules.** CI/CD should add verification queries for row counts, reference code lists, foreign keys, exception counts, and backfill outcomes. For large datasets, dedicated conversion jobs need health metrics and completion gates before running the contract step.

### Recommended Ownership Separation

- **Schema owner:** reviews DDL, compatibility, locks, indexes, and constraints.
- **Reference data owner:** reviews codes, semantics, and rules for adding/deprecating codes.
- **Business data owner:** approves mappings, exception handling, and reconciliation.
- **Release owner:** controls ordering, environments, deployment windows, and rollback authority.
- **CI/CD:** archives SQL evidence, migration status, and verification results.

## 20. Common Mistakes

| Mistake | Why It Is Dangerous | How to Fix |
|---|---|---|
| Calling every INSERT a "seed" | Can overwrite real business data | Classify by ownership and source of truth |
| Deleting and reloading an entire reference table | Can break foreign keys or wipe out customized values | Use stable codes, versioned changes, conditional updates |
| Mixing DDL and multi-million-row UPDATEs in one changeset | Hard to control transactions, locks, and recovery | Separate DDL, data migration, and verification; batch when needed |
| Adding NOT NULL before backfilling | Legacy data contains NULLs so migration fails | Expand first, backfill, verify, contract later |
| Mapping unrecognized values to a default automatically | Can corrupt payment/invoice statuses | HALT, report exceptions, and resolve with data owners |
| Trusting EXECUTED status to mean data is valid | History does not replace business verification | Reconcile counts, mappings, and actual data |
| Assuming DELETE rollback is always safe | Can delete codes already referenced by orders | Identify dependencies, consider a forward fix |
| Using MARK_RAN when data is not fully migrated | Masks an incomplete migration step | Mark ran only when equivalent state is proven |
| Backfilling without handling concurrent writes | Misses or overwrites newer changes | Dual-write, checkpointing, conditional updates, reconciliation |
| Seeding test data into production | Introduces fake records or wrong config | Use proper contexts/labels and isolated test environments |
| Editing an executed changeset as a "quick fix" | Breaks checksum and history consistency | Create a new changeset and test on a DB with history |

## 21. Capstone Exercise: Normalizing Order Statuses

### Problem Statement

The system currently holds 1.5 million orders in the purchase_order table. The status_text column contains NEW, New, PAID, Paid, CANCELLED, and some UNKNOWN values. Product wants to:

1. Have an order_status table managed as reference data.
2. Ensure every order has a status_code referencing the correct canonical code.
3. Keep the application running without full downtime during the backfill.
4. Never automatically convert UNKNOWN to NEW.
5. Make status_code NOT NULL and add a FOREIGN KEY once migration finishes.
6. Be able to explain and reconcile everything that changed.

### Design Approach

**Schema part:** create order_status, add nullable status_code, prepare indexes if needed, and finally add the FK and NOT NULL once data is valid.

**Reference part:** seed exactly the three codes NEW, PAID, CANCELLED; never reuse codes with different meanings. If multilingual display names are needed, consider a separate translation structure rather than changing codes.

**Business part:** profile status_text values; map variants approved by the data owner; route UNKNOWN into an exception list; backfill in batches; synchronize newly arriving records; reconcile unmigrated and mismapped row counts.

**Operational part:** test on a database clone with comparable data; review SQL; monitor locks and performance; block the contract step if unresolved exceptions remain.

**Rollback part:** plan to keep status_text during a compatibility window; never delete reference codes once orders use them; if safe rollback is impossible, define a forward-fix plan in advance.

### Self-Check Questions

1. Which category does the order_status table belong to? **The table and constraints belong to schema; the code rows are reference data.**
2. Which category do the 1.5 million order statuses belong to? **Business data.**
3. Is using loadData alone to re-insert all orders appropriate? **No**, because that is live operational data with ownership and history.
4. Is using onFail: MARK_RAN while UNKNOWN records remain valid? **No**, because the desired data state has not been reached.
5. Can NOT NULL be added before completing the backfill? **No**, because legacy rows or concurrently written rows may still lack status_code.
6. If an order transitions to PAID during the backfill, what must be protected? **Prevent overwriting the newer update with a stale snapshot; establish synchronization and reconciliation.**
7. What does a DATABASECHANGELOG record prove? **That Liquibase recorded the changeset execution result; it does not by itself prove all business rules are satisfied.**

## 22. Pre-Migration Decision Checklist

- [ ] Clearly classified the change: schema, reference data, or business data.
- [ ] Identified owner and source of truth for each data category.
- [ ] Reviewed whether reference data has stable codes and how changes are permitted.
- [ ] Avoided mixing sample data, secrets, or operational config into production canonical data.
- [ ] Separated DDL and DML into appropriate changesets or operational steps.
- [ ] Defined changelog/include ordering and dependencies between reference and business tables.
- [ ] Profiled input data, anomalous values, and mapping rules.
- [ ] Chosen among short transactions, batched backfills, or a standalone job based on scale.
- [ ] Evaluated concurrency and safeguards against overwriting newer records.
- [ ] Defined acceptance criteria using reconciliation queries or reports.
- [ ] Tested on both a fresh database and a database with history.
- [ ] Reviewed validate, status, update-sql, and rollback/forward-fix SQL.
- [ ] Planned for data-loss risks, FK dependencies, locks, and downtime.
- [ ] Scheduled the contract step only after data and application are compatible.
- [ ] Avoided modifying executed changesets to alter past history.

## 23. Key Takeaways

**Schema** defines database structure and invariants. **Reference data** is the set of canonical codes/values managed as an application contract. **Business data** consists of operational facts that usually cannot be wiped or rebuilt arbitrarily.

Liquibase is well suited for managing change history for both schemas and versioned data updates, but **execution strategy must depend on the data category**. For large tables, continuous writes, and strict audit requirements, extract backfills into a process with checkpointing, idempotency, and reconciliation rather than expecting one large changeset to handle everything.

Safe deployment depends on **accurate classification, clear ownership, sound migration ordering, verified data, feasible recovery, and compatibility across application versions** — not merely on Liquibase reporting a changeset as executed.
