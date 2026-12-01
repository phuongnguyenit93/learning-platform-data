# Renaming or Splitting Columns Across Multiple Releases

In the **Safe Deployments** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, renaming or splitting a column is a change that directly affects both the schema and the contract between the database and applications. A seemingly simple change—renaming full_name to display_name or splitting full_name into given_name and family_name—can break running older application versions, background jobs, reports, external integrations, and instances deployed on staggered schedules.

The scope of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson applies those principles to renaming or splitting columns across multiple releases, aiming to maintain compatibility, preserve data, and control deployment order.

Full focus of the module: Master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history. Practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

The appropriate strategy is typically **expand–migrate–contract**: expand the schema so both old and new code work together, migrate data and read/write traffic step by step, and remove old structures only when no version or component depends on them anymore.

## 1. Why Not Rename a Column Directly in One Release?

Suppose the database currently has a customer table with a full_name column. Application version 1 reads and writes this column:

~~~sql
SELECT id, full_name
FROM app.customer;
~~~

A new release wants to rename it to display_name. If the migration immediately executes:

~~~sql
ALTER TABLE app.customer
RENAME COLUMN full_name TO display_name;
~~~

then still-running version 1 instances may keep querying full_name and fail with column not found errors. This issue also surfaces in:

- Old instances during rolling deployments that have not yet been replaced.
- Workers, schedulers, or consumers running independently from the web application.
- Reports, BI, ETL, CDC, and operational scripts.
- Mobile apps or partners calling APIs under the old contract.
- A failed deployment job causing both old and new versions to coexist longer than expected.
- An application rollback procedure restoring old code after the schema has already changed.

The database does not know every place using a column. Liquibase can apply DDL successfully without being able to prove on its own that every consumer has switched to the new name.

Therefore, renaming a column in production should be treated as a multi-phase contract change. Keeping the old column during the transition gives application versions time to migrate without requiring full system downtime.

## 2. What Is Expand–Migrate–Contract?

The three phases serve distinct goals:

| Phase | Schema | Application and Data | Gate to Proceed |
|---|---|---|---|
| Expand | Add new column or structure, keep old structure | New code can read/write both; old code keeps using old structure | New structure exists and is compatible |
| Migrate | Keep both structures | Backfill, synchronize, gradually shift reads/writes to new structure | New data is complete and verified |
| Contract | Remove old column or unused structure | All consumers have migrated to the new structure | Zero old dependencies remain and rollback window has passed |

Each phase does not necessarily map 1:1 to a single release. One release may add only schema; the next may deploy dual-write; a separate job backfills data; another release switches reads; and a later release drops the old column.

The core principle is that **each step must be compatible with versions that can run concurrently**. Never assume deployments complete instantaneously or all processes upgrade at the same moment.

## 3. Mapping Consumers Before Making Changes

Before editing changelogs, locate every dependency on the old column:

- JPA/Hibernate entities, repositories, and native SQL.
- JDBC templates, stored procedures, and functions.
- REST/GraphQL services, serializers, and mappers.
- Batch jobs, schedulers, message consumers, and event handlers.
- Views, triggers, materialized views, and generated columns.
- Reports, dashboards, data warehouses, ETL, and CDC.
- Admin scripts, exports/imports, and operational tasks.
- Other applications or partners with direct database access.

Build a dependency table:

| Consumer | Reads Old Column | Writes Old Column | Independently Upgradable? | Owner |
|---|---:|---:|---:|---|
| API instances | Yes | Yes | Yes | Application team |
| Order worker | Yes | Yes | Yes | Operations team |
| Daily report | Yes | No | Yes | Data team |
| External ETL | Yes | No | May require coordinated schedule | Data platform |
| DB view | Yes | No | Follows migration | DBA |

If you do not know whether a consumer exists, you cannot conclude the old column is safe to drop. You may need query logs, audits, query stores, tracing, or confirmation from system owners.

Do not search for the column name only inside the current repository. Consumers may live in other repositories or outside the organization.

## 4. Defining the New Data Contract Before Adding Columns

Before writing the migration, define the exact semantics of the new column:

- Does the new column fully replace the old column or store only part of its information?
- What are the data type, length, precision, nullability, and default?
- Is there case, whitespace, or Unicode normalization?
- By what rules is legacy data transformed?
- Can the old value be reconstructed from the new value?
- Must the old column be kept as a reconciliation reference for some period?
- When the two columns differ, which source is authoritative?
- Which consumers need the old value and which need the new value?

Renaming a column is usually a verbatim value copy. Splitting one column into multiple columns often requires more complex transformation rules. For example, splitting full_name into given_name and family_name cannot always be done accurately by taking the last word of the string because personal names have multiple parts, prefixes, suffixes, and varying conventions.

If transformation cannot be deterministic, design a verification step or exception-handling workflow rather than assuming SQL can infer accurate data.

## 5. Column Rename Example: full_name to display_name

Suppose the application currently has:

~~~text
app.customer
  id
  full_name
~~~

The goal is to switch to display_name while still supporting older versions for a period of time.

### Release A — Expand

Add the new column as nullable and do not drop the old column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-001-add-customer-display-name"
      author: "team-db"
      comment: "Expand schema to migrate full_name to display_name"
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: customer
        - not:
            - columnExists:
                schemaName: app
                tableName: customer
                columnName: display_name
      changes:
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: display_name
                  type: VARCHAR(200)
                  constraints:
                    nullable: true
~~~

After this release:
- Old code continues reading/writing full_name.
- New code can be deployed, but must not yet assume display_name is populated.
- Do not add NOT NULL immediately when the new column is created.
- Do not drop full_name.

Preconditions halt execution if the table does not exist or the new column already exists in an unexpected state. If supporting databases modified manually is required, use a dedicated reconciliation workflow; never use MARK_RAN to hide discrepancies.

### Release B — Dual-Write and Backfill

The new application writes the same value to both full_name and display_name within the same transaction:

~~~java
@Transactional
public void updateCustomerName(long customerId, String name) {
    Customer customer = repository.findById(customerId)
        .orElseThrow();

    customer.setFullName(name);
    customer.setDisplayName(name);

    repository.save(customer);
}
~~~

This snippet illustrates the idea only. Actual update logic depends on entity mappings, optimistic locking, and repositories. The essential point is that both values are written atomically in the same transaction so one column does not succeed while the other fails.

Once all writers support dual-write or an equivalent sync mechanism exists, backfill missing historical rows:

~~~sql
UPDATE app.customer
SET display_name = full_name
WHERE display_name IS NULL;
~~~

This SQL is an example for a value-preserving rename with a nullable new column. For large tables, do not run a full-table UPDATE in a single transaction by default. You may need a primary-key-batched job with rate limiting, checkpoints, and lock/log monitoring.

The WHERE display_name IS NULL condition helps avoid overwriting newer values written by dual-write applications. However, race conditions must still be verified against how the application performs concurrent updates and the DBMS isolation level.

### Release C — Switch Reads to the New Column

Once backfill finishes and data is verified, the application can read display_name. Initially, dual-write can remain active so older versions or un-migrated jobs are unaffected.

Do not switch readers simply because the backfill job exited with code 0. Verify zero missing rows remain, data matches rules, and no old writer is introducing drift.

### Release D — Contract

Only when all consumers have switched to display_name should the old column be removed:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261210-001-drop-customer-full-name"
      author: "team-db"
      comment: "Contract after all consumers use display_name"
      preConditions:
        - onFail: HALT
        - columnExists:
            schemaName: app
            tableName: customer
            columnName: full_name
      changes:
        - dropColumn:
            schemaName: app
            tableName: customer
            columnName: full_name
~~~

This is an illustrative example. In production, a columnExists precondition is insufficient to prove all consumers have migrated. That condition must be verified via release workflows, telemetry, ownership, and an observation period.

Dropping a column destroys data in the old column. Before running it, ensure proper backups/retention and accept that rolling back the application to code that only knows full_name will no longer work once the column is dropped.

## 6. Splitting One Column into Multiple Columns

Suppose customer has full_name and a new requirement calls for given_name and family_name.

Old schema:

~~~text
customer
  id
  full_name
~~~

New schema:

~~~text
customer
  id
  full_name
  given_name
  family_name
~~~

Do not directly replace full_name with two columns in a single migration. First define splitting rules:

- Names may have one, two, or many components.
- Family names may consist of multiple words.
- Name order varies across countries/languages.
- Prefixes, suffixes, or middle names may exist.
- Consecutive whitespace, punctuation, and Unicode must be handled.
- Some records may lack sufficient information to derive both fields.

If business rules cannot split accurately, keep full_name as the original source during transition and ask users/upstream sources to confirm ambiguous records.

### Expand Schema

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-010-add-customer-name-parts"
      author: "team-db"
      changes:
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: given_name
                  type: VARCHAR(100)
              - column:
                  name: family_name
                  type: VARCHAR(150)
~~~

Do not set NOT NULL before backfilling and defining handling for rows missing data. Column sizes must be based on business requirements and supported DBMS limits.

### Migrate Data

SQL can be used if transformation rules are simple, deterministic, and tested. For personal names, it is usually better to use a function/domain service with explicit rules or a data confirmation process.

An example assuming a simple rule where strings always follow "given|family" and the delimiter never appears within components:

~~~text
full_name = "An|Nguyen"
given_name = "An"
family_name = "Nguyen"
~~~

This is only an example of strictly formatted data. Never apply arbitrary split operations to free-form name data.

After backfill:
- Count migrated rows.
- Count un-splittable rows.
- Check for empty/NULL values.
- Check for values exceeding length limits.
- Spot-check samples against original sources.
- Store an exception report and remediation decisions.

### Dual-Write

During transition, new writers can update full_name, given_name, and family_name in the same transaction according to a unified rule. If old writers knowing only full_name remain, use an adapter or sync mechanism so changes from old writers propagate to the new columns.

Do not allow two independent write paths to create conflicts without arbitration rules. If given_name/family_name is the new source of truth, define how full_name is reconstructed while old code still operates.

## 7. Dual-Read, Dual-Write, and Choosing the Authoritative Source

Dual-write does not automatically solve everything. Define the authoritative source at each phase.

| Phase | Reader | Writer | Authoritative Source |
|---|---|---|---|
| Before expand | Old column | Old column | Old column |
| After expand, before new app | Old column | Old column | Old column |
| Dual-write | Can read old or fallback new | Writes both | Defined by transition rules |
| Switch reader | Reads new, can fallback old if needed | Still writes both | New column once verified |
| After contract | Reads new only | Writes new only | New column |

Common read patterns:

**Prefer new column, fall back to old column:** useful when backfill is incomplete, but track fallback counts and do not let fallback mask missing rows indefinitely.

**Read new column only after backfill:** simpler, but requires strict transition gates.

**Dual-read and compare:** read both to detect discrepancies during observation. Do not keep long-term if it adds load or complexity.

When the two columns differ, never arbitrarily pick the non-NULL value. Know who wrote it, when, which version, and which business rule arbitrates.

## 8. Handling Race Conditions Between Backfill and New Writes

A backfill running concurrently with the application can encounter this scenario:

1. Job reads old full_name.
2. User updates name; application writes new full_name and display_name.
3. Job subsequently writes the old value into display_name.

If the job writes unconditionally, it can overwrite newer data.

Mitigations:

- Deploy dual-write before starting backfill.
- Backfill only rows where the new column is still NULL or lacks a completion marker.
- Use conditional updates based on version/updated_at where appropriate.
- Batch by primary key with short commits.
- Lock rows within the batch scope if DBMS and load allow.
- Persist checkpoints so the job can resume.
- Track updated and skipped row counts.
- Run post-backfill reconciliation to detect remaining drift.

Conditional update example:

~~~sql
UPDATE app.customer
SET display_name = full_name
WHERE id > :last_id
  AND id <= :batch_end
  AND display_name IS NULL;
~~~

The placeholders above are bound by a controlled job. Actual bind parameter syntax depends on the runner. The IS NULL condition avoids overwriting rows that already have new values, but does not replace verifying writer and backfill ordering.

If the application uses optimistic locking with a version column, the backfill job must respect version rules or use a compatible mechanism. Do not update directly bypassing version if that breaks concurrent modification detection.

## 9. Large Backfills: Resumable Jobs Rather Than One Giant DML Changeset

Liquibase is suited for managing change history, but not every large backfill belongs in a single UPDATE statement inside a changeset.

A full-table UPDATE can:
- Hold locks for a long time.
- Create a massive transaction.
- Bloat WAL/transaction logs.
- Cause replication lag.
- Increase undo/temp usage.
- Make rollbacks very expensive.
- Exceed startup/migration job timeouts.

Choose an appropriate option:

| Approach | Suitable When | Controls Needed |
|---|---|---|
| Small SQL changeset | Small table, fast operation, reversible | Transactions and locks |
| Batched SQL | DBMS and process allow clean partitioning | Checkpoints, retries, idempotency |
| Application job | Complex conversion rules or observability needed | Versioning, concurrency, auditing |
| DB stored procedure/job | Logic managed inside DB | DBMS-specifics and privileges |
| External migration worker | Very large dataset requiring load throttling | Ownership, resume, observability |

If backfill runs outside a Liquibase changeset, record completion status in an auditable way. A subsequent changeset can use preconditions or validation to confirm backfill passed before adding NOT NULL or dropping the old column.

Never mark a backfill changeset as executed if the job has not completed. Never use runAlways to repeat a backfill not designed to be idempotent.

## 10. Designing Changesets Across Release Milestones

A changeset sequence can be organized as follows:

| Milestone | Changeset/Job | Goal |
|---|---|---|
| Release A | add-display-name | Add new nullable column |
| Release B | application dual-write | Code writes both columns |
| Job B | backfill-display-name | Copy legacy data in batches |
| Release C | validate-display-name | Verify data and switch reader |
| Release D | stop-writing-full-name | Stop writing old column after old consumers drain |
| Release E | drop-full-name | Drop old column after observation window |

Application milestones do not have to be Liquibase changesets. Liquibase manages schema changes; applications and data jobs release through their own pipelines with explicit dependencies and completion criteria.

Each Liquibase changeset should:
- Have stable ID/AUTHOR/FILENAME.
- Represent one meaningful schema step.
- Include appropriate preconditions.
- Have a rollback if genuinely safe.
- Never be edited after deployment.
- Be tested on a database with representative data.
- Be executed from a reviewed changelog artifact.

## 11. Using Preconditions to Guard Each Step

An expand changeset example verifying the old table exists and the new column does not yet exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-020-expand-customer-display-name"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: customer
        - columnExists:
            schemaName: app
            tableName: customer
            columnName: full_name
        - not:
            - columnExists:
                schemaName: app
                tableName: customer
                columnName: display_name
      changes:
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: display_name
                  type: VARCHAR(200)
~~~

Preconditions only confirm object existence according to metadata read by Liquibase. They do not prove all data has been backfilled or all writers dual-write.

Before contract, an sqlCheck precondition can verify zero missing rows remain:

~~~yaml
preConditions:
  - onFail: HALT
  - sqlCheck:
      expectedResult: "0"
      sql: |
        SELECT COUNT(*)
        FROM app.customer
        WHERE display_name IS NULL
~~~

SQL syntax and return values must be tested on the target DBMS. Even when the result is 0, it does not prove no old writer will introduce missing data after the check runs. Stop old writers or ensure all active writers maintain the new column before contracting.

Never use onFail: MARK_RAN to bypass unmet conditions. If the new column still contains NULLs, recording the contract changeset as executed leaves history and schema inconsistent.

## 12. Checking Data Before Tightening Constraints

After backfill, you may want to make the new column NOT NULL, UNIQUE, or add an FK. Do not do so before checking:

- Remaining NULL row count.
- Empty or whitespace-only values.
- Values exceeding length limits.
- Duplicates under business rules.
- Unmappable values.
- FKs lacking parent records.
- Whether active writers continue creating invalid data.

Duplicate check example:

~~~sql
SELECT display_name, COUNT(*)
FROM app.customer
WHERE display_name IS NOT NULL
GROUP BY display_name
HAVING COUNT(*) > 1;
~~~

This is an illustrative query only. If uniqueness is case-insensitive or requires Unicode normalization, the check must apply the exact same rules as the target DBMS constraint/index.

For split columns, NOT NULL rules may differ:
- given_name required while family_name may be empty.
- Some customer types lack personal names.
- Organizational records use legal_name instead of given_name/family_name.

Constraints must reflect the domain model, not merely fit a test fixture.

## 13. Renaming in JPA Entities and APIs Across Releases

When using JPA, do not switch the mapping to the new column before the column exists in every database instances can access.

Example entity during dual-write:

~~~java
@Entity
@Table(name = "customer", schema = "app")
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name")
    private String legacyFullName;

    @Column(name = "display_name")
    private String displayName;
}
~~~

The service can write both:

~~~java
@Transactional
public void changeDisplayName(Customer customer, String value) {
    customer.setLegacyFullName(value);
    customer.setDisplayName(value);
    repository.save(customer);
}
~~~

During reader switch, the API can return display_name, but consider legacy contracts. If clients consume the JSON field fullName, renaming the API response field is a separate contract change. Database columns, Java properties, and JSON properties do not need to change in the same release.

You can temporarily keep the old API field name while database mappings switch, or support both response fields with a deprecation timeline. Document which API versions and clients still depend on it.

Do not deploy @Column(name="display_name") before the expand changeset runs. Conversely, do not drop full_name while old entities or native queries still reference it.

## 14. Splitting Columns and Domain Model Mapping

When splitting full_name into given_name/family_name, the entity might look like:

~~~java
@Entity
@Table(name = "customer", schema = "app")
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name")
    private String legacyFullName;

    @Column(name = "given_name")
    private String givenName;

    @Column(name = "family_name")
    private String familyName;
}
~~~

During transition:
- Read the two new columns when valid data exists.
- Fall back to full_name for unmigrated rows.
- Writers must update fields according to domain rules.
- While old code still writes full_name, re-sync the new columns or keep the old column temporarily authoritative.
- Track fallback counts and un-splittable row counts.

Do not auto-split names inside getters or setters without explicit domain rules. Conversion logic should be tested independently across languages and edge-case inputs.

If full_name cannot be reconstructed identically from given_name/family_name, preserve the original during transition or retain an explicit source field until business confirms it is no longer needed.

## 15. Controlling Deployment Order and Rolling Releases

An illustrative deployment sequence:

~~~text
1. Release A: migration adds new column
                 |
                 v
2. Release B: deploy dual-write code, still reading old column
                 |
                 v
3. Job: backfill old data into new column
                 |
                 v
4. Verify: check parity and exception rows
                 |
                 v
5. Release C: switch reader to new column
                 |
                 v
6. Observe: monitor fallbacks, errors, and old consumers
                 |
                 v
7. Release D: stop dual-writing old column
                 |
                 v
8. Release E: migration drops old column
~~~

Do not run step 8 merely because step 5 completed. Confirm:
- Zero old instances remain.
- Zero old workers/jobs remain.
- External consumers have migrated.
- Views/triggers/reports no longer reference it.
- Query logs or telemetry show zero access to the old column over the chosen observation window.
- Backups/retention comply with policy.
- Application rollback plans no longer depend on the old column or the rollback window has expired.

In rolling deployment environments, you may need to wait across multiple release cycles or longer than the lifespan of batch/scheduled jobs. Do not rely solely on web server deployment status.

## 16. When to Use Triggers or Views for Compatibility?

In some systems, old and new code cannot be upgraded simultaneously. Compatibility layers can be used:

- Views mapping old column names to new columns.
- Triggers synchronizing old and new columns.
- Stored procedures acting as a shared write layer.
- Adapter services translating between old and new contracts.

These mechanisms carry costs:
- Triggers can cause infinite loops or overwrite data.
- Views may not support all write operations.
- Trigger semantics and ordering differ across DBMSs.
- Debugging data issues becomes harder because write paths are hidden outside application code.
- When dropping the old column, the compatibility layer must also be removed in order.

Use only when necessary and test on the real DBMS. If applications can implement explicit dual-write, that is usually easier to observe. Never use triggers by default to mask lack of a rollout plan.

## 17. Rollback at Each Phase

Rollback behaves differently at every phase:

| Phase | Usually Feasible Rollback? | Conditions |
|---|---|---|
| Expand only, no new writers yet | Usually easy | Drop new column if no data needs preserving |
| Dual-write | Possible | Old code still reads and both columns are synced |
| Backfill | Limited | Know which data job created; can retain or restore source |
| Reader switched | Depends | Old column still synced and old code compatible |
| Stopped writing old column | Harder | Must reverse-sync or have source data |
| Dropped old column | No simple rollback | Requires restore/forward fix and risks historical data loss |

A Liquibase rollback for addColumn can drop the new column, but if applications have written data to it, rollback deletes that data. Therefore, DDL rollback is not automatically a safe rollback.

After contract:
- Do not expect rolling back the application image alone to suffice.
- You may need backup restore or forward fix.
- If recreating the old column is required, old values may not be accurately recoverable from the new column.
- Account for API/event consumers and data created during the transition.

Before contract, keep dual-write or reverse sync active for the approved rollback duration. After contract, clearly mark the point of no return and require release approval.

## 18. Never Edit Executed Changesets to Rename Columns

A common mistake is going back to an old changeset, changing full_name to display_name, or editing SQL of an already-executed migration.

This causes checksum mismatches because the changeset content differs from MD5SUM stored in DATABASECHANGELOG. It also makes history stop reflecting what actually ran in prior environments.

The right approach:
- Keep old changesets immutable.
- Add a new expand changeset.
- Execute backfill via managed changesets or jobs.
- Add a contract changeset once criteria are met.
- Keep ID/AUTHOR/FILENAME stable.
- Never use clear-checksums or validCheckSum to mask history edits.

Even if one database has not run the old changeset yet, do not edit source based solely on that environment. Consider all shared environments and released artifacts. A changeset may already have run in staging even if not yet in production.

## 19. Testing Migrations on Databases with Data

A fresh install cannot catch every issue with renaming/splitting columns. Representative fixtures are needed:

- Empty table.
- Single row with normal values.
- NULL values.
- Empty strings and whitespace.
- Strings near max length.
- Unicode and diacritics.
- Non-standard formats.
- Multiple consecutive updates.
- Rows modified mid-backfill.
- Records created during transition.
- Deleted or soft-deleted records.
- Data with relationships to other tables.

Tests must verify:
1. New column is added without breaking old code.
2. Dual-write code writes both accurately.
3. Backfill does not overwrite newer changes.
4. Re-running the job does not corrupt or duplicate data.
5. Exception rows are reported.
6. New reader handles migrated and unmigrated data per policy.
7. Zero missing rows remain before tightening constraints.
8. Contract runs only after preconditions are satisfied.
9. Old application versions no longer query the dropped column.
10. History and checksums accurately reflect changesets.

## 20. Compatibility Testing Across Application Versions

During rolling deployments, multiple versions may coexist. Build a compatibility matrix:

| Schema | App v1 (old) | App v2 (dual-write) | App v3 (read-new) |
|---|---|---|---|
| S0: old column only | Yes | No | No |
| S1: old + new | Yes | Yes | Yes if fallback exists |
| S2: new backfilled | Yes if old column maintained | Yes | Yes |
| S3: old dropped | No | No if still writing old | Yes |

Adjust this matrix for your real code. The goal is to identify every schema/application pair that can coexist during rollout.

Tests to run:
- Old app on expanded schema.
- New dual-write app on expanded schema.
- New app reading new column after backfill.
- Old app prevented from running on contracted schema.
- Old and new jobs coexisting during transition if applicable.
- Code rollback before and after each milestone.

Never deploy the contracted schema while old instances remain behind a load balancer, old workers are running, or jobs could restart using old artifacts.

## 21. Tracking Progress and Phase-Gate Criteria

Do not move from migrate to contract based on gut feeling. Require explicit metrics and criteria.

Useful metrics:
- Total row count.
- Backfilled row count.
- Remaining NULLs in the new column.
- Rows where both columns differ under standard rules.
- Conversion error count.
- Processing time per batch.
- Lock waits and transaction duration.
- Replication lag.
- Reader fallback invocations to the old column.
- Queries/consumers still touching the old column.
- Application and job error rates.

Example criteria:
- 100% of in-scope rows have valid new values or approved exceptions.
- Zero unexplained discrepancies between old and new columns.
- Zero reader fallbacks within the defined observation window.
- Zero old writers observed for at least the longest job/consumer lifecycle.
- All instances and workers running compatible versions.
- Backup/restore and recovery plans confirmed.

Thresholds and observation windows depend on workload, SLAs, and consumer lifecycles. Do not hardcode one fixed number for every system.

## 22. Creating Controlled Contract Changesets

A drop-column changeset should live in a separate release with preconditions:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261210-010-contract-customer-full-name"
      author: "team-db"
      comment: "Drop old column after migration completes"
      preConditions:
        - onFail: HALT
        - columnExists:
            schemaName: app
            tableName: customer
            columnName: full_name
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.customer
              WHERE display_name IS NULL
      changes:
        - dropColumn:
            schemaName: app
            tableName: customer
            columnName: full_name
~~~

The SQL check only verifies zero NULL display_name rows at evaluation time. It does not prove all consumers stopped reading full_name or no old writers continue running. Those conditions must be verified outside the database via release gates and telemetry.

An automatic dropColumn rollback cannot restore lost data without a copy. You can leave rollback undeclared and specify forward recovery, or archive old data per policy before dropping. Never declare a fake rollback just to check a box.

## 23. Using Tags and Release Gates to Control Milestones

Liquibase can use tags or changeset markers to mark a deployment milestone. Tags help identify historical points, but do not replace operational gates.

A contract release gate may require:
- Expand and migrate release tags deployed.
- Backfill job completed.
- Parity report passed.
- Consumer inventory confirmed.
- Zero queries on the old column during the observation window.
- New application version stable.
- Approval from database and application owners.

Pipelines can run validate, status, and update-sql prior to update. However, consumer/telemetry conditions must be evaluated by jobs or processes with access to that data; Liquibase preconditions cannot automatically know the state of external services.

Never use contexts/labels as the sole mechanism to prevent premature contract. A misconfigured filter can execute a migration on an unintended environment.

## 24. Common Failure Scenarios

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Old app errors with column not found | Column dropped/renamed before old instances drained | Restore compatibility if possible; deploy in phases |
| New column still has NULLs after backfill | Exception rows, missed rows, or old writers | Audit by key, handle exceptions, and run reconciliation |
| Two columns hold different values | Non-atomic dual-write or multiple writers | Identify source of truth, fix write path, and reconcile data |
| Backfill overwrites newer values | Unconditional update or race | Use conditions/versioning/locking and re-audit |
| Backfill job runs forever | Large batches, missing indexes, locks, or poor query | Check execution plan, batch, and throttle load |
| NOT NULL fails | Remaining NULLs or un-migrated writers | Do not bypass; fix data and writers |
| Drop column blocked | Dependent views/FKs/indexes/routines remain | List dependencies and sequence changes |
| App rollback hits incompatible schema | Old column dropped or sync stopped | Forward fix/restore; do not merely roll back image |
| Checksum mismatch | Edited already-deployed changeset | Restore original migration and add a new changeset |
| Reports still use old column | External consumer missed in inventory | Coordinate with owner and defer contract |
| API field change breaks clients | Changed database and API together | Version/deprecate API independently |
| Sync trigger loops infinitely | Bidirectional writes without guard rules | Fix trigger or enforce single source of truth |
| Old job reruns after contract | Old scheduler/worker artifacts still exist | Block old artifacts and verify all consumers |
| Backfill finishes with wrong data | Incorrect splitting/normalization rules | Halt cutover, restore from source, and process exceptions |

When an error occurs, determine the current phase and actual state of both columns before retrying. Never drop or rename additional objects just to turn a pipeline green.

## 25. Practice Exercise: Renaming a Column Across Three Releases

**Context:** Table app.customer has full_name. Product wants display_name and requires rolling deployment support.

### Part A — Expand Release

1. Create the add-display-name changeset.
2. Run validate and update-sql.
3. Apply to a test database containing data.
4. Verify full_name still exists and new display_name is nullable.
5. Run the old app against the new schema and confirm zero errors.

### Part B — Dual-Write and Backfill Release

1. Deploy code writing both full_name and display_name in the same transaction.
2. Create new records and update existing records.
3. Run batched backfill updating only rows where display_name is NULL.
4. Simulate a concurrent update while backfill runs.
5. Verify the job does not overwrite newer values.
6. Count NULL rows and compare both columns.

### Part C — Switch Reader

1. Run new app version reading display_name.
2. Monitor fallback to full_name.
3. Check workers, reports, and external consumers.
4. Run smoke tests and monitor errors.
5. Stop dual-writing only after all old readers/writers are gone and rollback decisions are settled.

### Part D — Contract

1. Confirm zero consumers use full_name.
2. Check database dependencies.
3. Ensure backup/retention per policy.
4. Run preconditions and update-sql.
5. Review the dropColumn changeset.
6. Run the migration on a test database.
7. Verify the new application functions properly.
8. Test recovery procedures; explicitly document that data cannot be restored by automatic rollback.

### Self-Check Questions

- Why not rename the column directly in the first release? **Because old application versions may still read/write the old column name during rolling deployments.**
- Why add the new column nullable first? **So old code keeps working and data has time to be backfilled.**
- How must dual-write be implemented? **Update both columns in one transaction or via a sync mechanism with equivalent consistency.**
- Can backfill overwrite new data? **Yes, if updates are unconditional or race conditions are unhandled.**
- When should readers switch to the new column? **After backfill and reconciliation pass, while writers maintain new data.**
- When should the old column be dropped? **After all consumers have migrated, the rollback window expires, and release gates are approved.**
- Can you roll back the application after dropping the old column? **Do not assume so; compatible schemas, forward fixes, or restores are needed.**
- Should an already-run expand changeset be edited to rename a column? **No.** Keep changesets immutable and add new changesets for each phase.

## 26. Checklist Before Renaming or Splitting Columns

**Discovery and Design**
- [ ] Inventoried all readers/writers, jobs, reports, views, and external consumers.
- [ ] Defined semantics, type, nullability, and conversion rules for the new column.
- [ ] Identified the authoritative data source at each phase.
- [ ] Analyzed ambiguous data and irreversible cases.
- [ ] Created a schema/application version compatibility matrix.

**Expand and Migrate**
- [ ] Changeset only adds new structures without removing old structures.
- [ ] New column has nullability compatible with current data.
- [ ] Dual-write code deployed before or alongside starting backfill.
- [ ] Backfill supports batching/checkpointing and resumes after interruption.
- [ ] Update conditions avoid overwriting newer values.
- [ ] Metrics exist for completed rows, NULLs, mismatches, and conversion errors.
- [ ] Tested edge-case data and concurrency.

**Cutover and Contract**
- [ ] New reader deployed and observed stable.
- [ ] Zero old consumers seen over an appropriate observation window.
- [ ] Zero remaining dependencies in views, triggers, routines, reports, or ETL.
- [ ] Preconditions and release gates verified.
- [ ] Contract SQL reviewed on the target DBMS.
- [ ] Backup/retention and recovery plans confirmed.
- [ ] Drop-column changeset lives in a separate release with approval.

**History and Operations**
- [ ] Already-deployed changesets untouched.
- [ ] ID/AUTHOR/FILENAME stable.
- [ ] Checksums and DATABASECHANGELOG verified after each step.
- [ ] Rollback evaluated per phase.
- [ ] Forward fix planned when changes are irreversible.
- [ ] CI/CD deploys in sequence using the exact tested artifact.
- [ ] Confirmed zero old applications/jobs remain after contract.

**Conclusion:** safely renaming or splitting columns is a contract transition between the database and multiple application versions. Expand the schema first so old code keeps running; migrate data via controlled backfill and dual-write; switch readers after verification; and contract only when zero old consumers remain and the rollback window has passed. Liquibase records each step with immutable changesets, preconditions, and deployment history, while CI/CD, telemetry, and data checks confirm when to advance phases. This approach reduces downtime, preserves data, and enables rolling deployments across multiple releases.
