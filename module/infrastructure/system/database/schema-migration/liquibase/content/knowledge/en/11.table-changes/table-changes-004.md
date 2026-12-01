# Renaming Tables, Renaming Columns, and Impact on Application Code

In the **Table Changes** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, renaming a table or column is a migration that appears simple in SQL yet typically carries higher compatibility risk than adding a new object. Liquibase provides the **renameTable** and **renameColumn** change types to describe changes in a structured way, tracked via changelogs, changesets, checksums, and the DATABASECHANGELOG history table. However, a successful database rename does not automatically mean that the application, reports, background jobs, and integrated systems continue working.

This lesson explains how to write rename migrations, verify current state using preconditions, plan rollbacks, assess dependencies, and coordinate releases across development, staging, and production via Spring Boot or CI/CD. The key focus is distinguishing **physical name changes in the database** from **contract changes consumed by application code**.

## 1. Context and Objectives

Suppose an application uses a customer table with columns id, full_name, and email. After aligning the domain model, the team wants to:

- Rename table **customer** to **customer_account**.
- Rename column **full_name** to **display_name**.
- Preserve customer data, relationships, and integrity.
- Update the Java/Spring Boot application and related queries.
- Prevent older application instances from failing during rollout, if the system requires rolling deployments.

These are two separate engineering tasks:

1. **Schema migration:** changing object names in the database, recorded in DATABASECHANGELOG.
2. **Application migration:** updating ORM mappings, native SQL, queries/reports, APIs/DTOs, and data consumers.

If you perform only step 1, SQL from the old application will fail because the old table/column names no longer exist. If you perform only step 2, the new application will fail because the new names do not exist yet. Therefore, choosing the deployment order is part of migration design.

## 2. Renaming vs. Creating New Objects and Copying Data

Operations that are commonly confused:

| Operation | Meaning | Primary Risk |
|---|---|---|
| renameTable | Renames an existing table | SQL code and systems depending on the table name can break |
| renameColumn | Renames a column in an existing table | ORM mappings, SELECT/INSERT/UPDATE, and data contracts can break |
| createTable then copy data | Creates a new table and migrates data over | Requires data synchronization, foreign key handling, and cutover strategy |
| addColumn + backfill | Creates a new column and populates legacy data | Must manage concurrent reads/writes and data generated during transition |
| dropTable/dropColumn | Drops an object | Can cause data loss and break incompatible applications |

A rename command usually does not require copying all data to another object. However, exact impacts on locks, views, triggers, permissions, query caches, and transactions depend on the DBMS. Never assume every DBMS handles renames identically simply because Liquibase syntax looks similar.

## 3. Renaming Tables with renameTable

### Basic YAML Changelog

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-rename-customer-table"
      author: "team-db"
      comment: "Rename customer table to customer_account"
      changes:
        - renameTable:
            schemaName: app
            oldTableName: customer
            newTableName: customer_account
      rollback:
        - renameTable:
            schemaName: app
            oldTableName: customer_account
            newTableName: customer
~~~

Key attributes:

- **oldTableName:** table name when the changeset begins.
- **newTableName:** desired table name after execution.
- **schemaName:** schema containing the table; specify explicitly when the database has multiple schemas.
- **catalogName:** may be required if the DBMS organizes objects by catalog.
- **id, author, and changelog path:** together form the historical identity of the changeset.

In this example, the rollback renames in the reverse direction. Liquibase may support automatic rollback for certain rename changes, but declaring rollback explicitly makes intent clear to reviewers. **Rolling back a table rename does not automatically revert deployed application code**, nor does it guarantee all dependent objects continue working once renamed back.

### Adding Preconditions to Verify State

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-rename-customer-table"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
            - tableExists:
                schemaName: app
                tableName: customer
            - not:
                - tableExists:
                    schemaName: app
                    tableName: customer_account
      changes:
        - renameTable:
            schemaName: app
            oldTableName: customer
            newTableName: customer_account
      rollback:
        - renameTable:
            schemaName: app
            oldTableName: customer_account
            newTableName: customer
~~~

The precondition requires that **the old table exists** and **the new table does not exist**. If both exist, or both are missing, the migration halts for investigation rather than guessing state. This is safer than blindly setting onFail: MARK_RAN everywhere. MARK_RAN marks the changeset as executed without performing the rename; thus history may no longer reflect the expected structure.

Preconditions are verification checks, not an absolute lock preventing another process from modifying the schema between check time and execution time. Release workflows must restrict concurrent DDL changes.

## 4. Renaming Columns with renameColumn

### Syntax on the Renamed Table

After renaming customer to customer_account, column full_name can be renamed to display_name:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002-rename-customer-display-name"
      author: "team-db"
      comment: "Rename full_name column to display_name"
      preConditions:
        - onFail: HALT
        - and:
            - tableExists:
                schemaName: app
                tableName: customer_account
            - columnExists:
                schemaName: app
                tableName: customer_account
                columnName: full_name
            - not:
                - columnExists:
                    schemaName: app
                    tableName: customer_account
                    columnName: display_name
      changes:
        - renameColumn:
            schemaName: app
            tableName: customer_account
            oldColumnName: full_name
            newColumnName: display_name
            columnDataType: VARCHAR(150)
      rollback:
        - renameColumn:
            schemaName: app
            tableName: customer_account
            oldColumnName: display_name
            newColumnName: full_name
            columnDataType: VARCHAR(150)
~~~

Attributes:

- **tableName:** current table name; here it is customer_account, **no longer customer**.
- **oldColumnName/newColumnName:** old and new names of the same column.
- **columnDataType:** existing data type; whether it is required and how it is processed vary by DBMS (notably in MySQL/MariaDB). You must obtain the actual column type rather than guessing from the name.
- **schemaName:** identifies the schema containing the table.

If the table-rename step has not run yet, the column-rename changeset in this example will not find customer_account to modify. When deploying dependent changes, maintain proper **changelog ordering**; Liquibase does not reorder changesets based on numbers in their id.

**RenameColumn is not alterColumnDataType.** Renaming is typically designed to preserve column values and data type; if you need to change the type or clean data, express that goal in a separate verified migration.

## 5. Two Ways to Organize Rename Migrations

### Approach 1: Two Independent Changesets

Use one changeset for renameTable and one changeset for renameColumn as shown earlier. Advantages:

- Provides two clear history checkpoints in DATABASECHANGELOG.
- Makes reviewing the SQL of each change straightforward.
- Allows splitting releases if application compatibility permits.
- Rolling back multiple changesets generally runs in reverse order: rename the column back to full_name, then rename the table back to customer.

Disadvantage: if the DBMS does not support full transactional DDL, the first changeset can succeed while the second fails. The database is left in an intermediate state requiring a specific remediation procedure.

### Approach 2: One Changeset Containing Two Changes

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-003-rename-customer-contract"
      author: "team-db"
      changes:
        - renameTable:
            schemaName: app
            oldTableName: customer
            newTableName: customer_account
        - renameColumn:
            schemaName: app
            tableName: customer_account
            oldColumnName: full_name
            newColumnName: display_name
            columnDataType: VARCHAR(150)
      rollback:
        - renameColumn:
            schemaName: app
            tableName: customer_account
            oldColumnName: display_name
            newColumnName: full_name
            columnDataType: VARCHAR(150)
        - renameTable:
            schemaName: app
            oldTableName: customer_account
            newTableName: customer
~~~

This approach expresses a tightly coupled contract change. However, if both operations cannot be guaranteed atomic on the target DBMS, a mid-flight failure can still leave the schema partially updated. **The two patterns in this section are alternatives; do not run both sequentially on the same database.**

Deciding whether to split or combine changesets should be based on deployment boundaries, transactionality, rollback, and observability, not merely YAML line count.

## 6. Liquibase Generates Different SQL per DBMS

Liquibase translates renameTable/renameColumn change types into SQL understood by the target DBMS. Illustrative example of operational intent:

~~~sql
-- Illustrative PostgreSQL syntax; not standard SQL for every DBMS.
ALTER TABLE app.customer RENAME TO customer_account;
ALTER TABLE app.customer_account RENAME COLUMN full_name TO display_name;
~~~

On other DBMS engines, syntax can differ: some require specifying the full column definition, some provide dedicated stored procedures for renaming, or have special rules for schemas/catalogs. DBMS engines also vary in:

- Ability to roll back DDL inside a transaction.
- Locks and query-blocking duration during rename.
- Automatic updates to foreign key, view, or stored procedure metadata.
- Handling of quoted identifiers and case sensitivity.
- Driver-level support and limitations for renameColumn/renameTable.
- Rules for renaming auxiliary objects and permissions.

Do not override with handwritten SQL purely out of familiarity when Liquibase offers an appropriate change type. Abstract change types are usually easier to maintain across multiple DBMS engines, though you must still inspect the actual SQL via **update-sql** on the exact Liquibase and DBMS versions.

In particular, a rename may be a relatively fast metadata update yet still require a **schema lock** or DDL lock for a period of time. Low average duration does not mean zero impact on active requests.

## 7. Impact on Constraints and Dependent Database Objects

Renaming a table or column does not affect only the renamed object itself. Before migrating, inventory all objects referencing the old names.

| Component | Risk to Assess |
|---|---|
| Primary key and unique constraints | Constraints may remain intact, yet naming conventions may still embed old table/column names |
| Foreign keys | FKs may be maintained across renames by the DBMS, but names and external scripts may break |
| Indexes | Indexes may keep functioning, yet index names do not automatically reflect the new names |
| Views/materialized views | Definitions or dependencies may be adjusted, left unchanged, or become invalid depending on the DBMS |
| Triggers/functions/procedures | Dynamic SQL or text bodies referencing old names can break |
| Sequences and default expressions | Check dependencies, sequence names, and identity/serial behavior |
| Permissions/grants | Object privileges may persist or require updates depending on operation and DBMS |
| Partitions/table inheritance | Some DBMS engines have special rules when renaming parent/partition tables |
| CDC/replication | Event schemas, topic table names, and connector configurations may change |
| Jobs/ETL/reports | Scripts or BI models may still reference old names |

A constraint name such as **fk_order_customer** does not necessarily rename itself to **fk_order_customer_account** upon renameTable. If object names need standardization, treat that as a separate reviewed change. Never conclude a constraint is gone just because its name looks old; query metadata and verify actual relationships.

### Comparing Metadata Before and After

On PostgreSQL, you can use read-only queries such as:

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'app'
  AND table_name IN ('customer', 'customer_account');

SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name IN ('customer', 'customer_account')
  AND column_name IN ('full_name', 'display_name');
~~~

Verify keys and indexes using system catalogs or appropriate metadata tools. These queries do not prove all dependencies or data correctness; they show only part of the schema state. When using MySQL, SQL Server, Oracle, or another DBMS, adjust the metadata queries accordingly.

## 8. Direct Impact on Java/Spring Boot Code

If the application uses JPA/Hibernate, mappings typically contain table and column names. Before migration:

~~~java
@Entity
@Table(name = "customer", schema = "app")
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name", length = 150)
    private String fullName;

    @Column(name = "email")
    private String email;
}
~~~

After the database rename and with the compatible new application:

~~~java
@Entity
@Table(name = "customer_account", schema = "app")
public class Customer {
    @Id
    private Long id;

    @Column(name = "display_name", length = 150)
    private String fullName;

    @Column(name = "email")
    private String email;
}
~~~

The Java field name **fullName** does not strictly have to change to displayName. What matters to the ORM is mapping to the physical column that actually exists. If you also want to rename the Java property, audit getters/setters, mappers, DTOs, JSON serialization, business logic, and related API contracts.

In Spring Boot, an example schema validation configuration:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

**ddl-auto: validate** lets Hibernate partially check consistency between entity mappings and the database at startup, but it does not replace migration verification or validate native queries. Never allow Hibernate to automatically modify production schemas to "patch" an incomplete migration.

### Places More Easily Overlooked Than Entity Mappings

- Repositories using **nativeQuery = true** or JdbcTemplate.
- Queries in MyBatis XML, jOOQ code generation, or stored procedures.
- Entity relationships with **@JoinColumn** if FK columns were also renamed.
- Schema-based code generators and DTO/MapStruct mappers.
- Batch jobs/cron tasks, event consumers, CSV exports, BI dashboards.
- External services querying the database directly, CDC connectors, or ETL pipelines.
- Test fixtures, seed SQL, migration tests, operational SQL runbooks.
- Table-level permission configurations and DBA procedures.

Example of an old query:

~~~sql
SELECT id, full_name
FROM app.customer
WHERE id = ?;
~~~

This will be incompatible with the post-rename schema. The new application query must use:

~~~sql
SELECT id, display_name
FROM app.customer_account
WHERE id = ?;
~~~

To preserve the field name in an API response, you can use an alias:

~~~sql
SELECT id, display_name AS full_name
FROM app.customer_account
WHERE id = ?;
~~~

An alias is a **result column name**, not a recreation of the full_name column on the table. It helps certain mappers/DTOs remain compatible, yet it does not fix old INSERT/UPDATE statements. Do not treat SELECT aliases as a complete solution for rolling deployments.

## 9. API Contracts Differ from Database Contracts

A service can store data in the display_name column while still returning a JSON field named fullName because the API already published that contract. Conversely, renaming a Java property may cause serialization libraries to change the JSON field unless explicitly configured.

Separate three layers:

1. **Database:** app.customer_account.display_name.
2. **Domain/Java:** Customer.fullName or Customer.displayName.
3. **API/event:** fullName, displayName, or whichever field name the client contract specifies.

You do not need to change all three layers simultaneously without a business requirement. In many cases, renaming database objects is purely internal technical refactoring. Keeping the API stable reduces blast radius and risk for mobile apps, frontends, or downstream services.

If the API/event contract must also change, establish a versioning policy or deprecation window. Never treat Liquibase as a mechanism for automatically renaming JSON fields or event topics.

## 10. Why Direct Renaming Easily Causes Failures During Rolling Deployments

Consider two application versions:

| Component | Old Version A | New Version B |
|---|---|---|
| Table name in queries | app.customer | app.customer_account |
| Column name in queries | full_name | display_name |
| Compatible schema | Before rename | After rename |

If the rename migration runs **before** all Version A instances stop serving requests, Version A tries to access old names and fails. If Version B is deployed **before** the rename migration, Version B accesses new names that do not exist yet.

This is a bidirectional incompatibility inside a single rename step. Liquibase's DATABASECHANGELOGLOCK only coordinates Liquibase migrations on a database; it **does not lock application traffic** and cannot make two incompatible application versions coexist.

In systems that permit downtime, you can use a coordinated deployment window:

1. Block traffic/writes as planned.
2. Stop or drain instances using the old schema.
3. Run the Liquibase rename with reviewed SQL.
4. Start the new application and run smoke tests.
5. Re-enable traffic once stable.

For systems requiring rolling or zero-downtime deployments, **a direct rename is usually not an appropriate first step**. Design an intermediate compatibility phase instead.

## 11. The Expand–Migrate–Contract Strategy for Column Renames

A common pattern avoids renaming the physical column immediately, instead transitioning to a new column across release waves. Example: full_name -> display_name in table customer.

### Phase 1 — Expand: Add the New Column

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010-expand-display-name"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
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
                  type: VARCHAR(150)
~~~

After this step, both full_name and display_name exist. Version A instances continue operating against the old column; Version B instances can be updated to recognize the new column.

**Do not add a NOT NULL constraint to display_name immediately** if existing rows require backfilling or older versions still write only full_name. Adding NOT NULL too early can cause writes to fail.

### Phase 2 — Deploy Compatible Application Code

During the transition phase:

- Upgraded writers **synchronously write** both full_name and display_name on mutations.
- New readers can prefer display_name and fall back to full_name if data has not finished migrating.
- Update transactions must avoid leaving the two columns inconsistent.
- If old writers remain active and write only full_name, you need a corresponding DB-level sync mechanism or controlled rollout sequencing; upgrading only part of the writers is insufficient.

Example read logic:

~~~sql
SELECT id, COALESCE(display_name, full_name) AS effective_name
FROM app.customer;
~~~

**COALESCE** falls back only when display_name is NULL. It cannot detect empty strings, stale values, or cases where an old writer updated full_name after display_name already held a value. Therefore, never treat a read fallback as a complete data synchronization mechanism.

To prevent lost updates, designate the **source of truth** in each phase. While old writers remain active, keep full_name as the source of truth and reliably synchronize to display_name. Once all writers are upgraded, shift the source of truth to display_name.

### Phase 3 — Backfill Data

Illustrative update intent:

~~~sql
UPDATE app.customer
SET display_name = full_name
WHERE display_name IS NULL;
~~~

On large tables, avoid running a full-table UPDATE in a single long transaction by default. Design a batched backfill keyed by primary key, with checkpoints, lock/replication-lag monitoring, and safe resumability. Handle rows inserted or updated **while** the backfill is running.

A simple backfill using WHERE display_name IS NULL may skip rows that already had an older display_name when writer A later modifies full_name. Hence, write-synchronization rules and cutover timing matter more than the UPDATE statement itself.

If you need Liquibase to execute the backfill, you can create a dedicated changeset or reference a sqlFile. However, for millions of rows taking hours to process, a dedicated orchestrated data job with auditing and checkpoints may be more suitable. Tool selection must preserve progress verification and recovery capabilities.

### Phase 4 — Switch All Readers and Writers to the New Name

End the compatibility phase only after verifying that all services, workers, reports, and consumers no longer depend on full_name. Measure old-column access using application logs, query observability, or appropriate tooling—do not rely solely on a build having deployed cleanly.

You can add data verification checks:

~~~sql
SELECT COUNT(*) AS missing_new_value
FROM app.customer
WHERE display_name IS NULL AND full_name IS NOT NULL;
~~~

This query illustrates just one reconciliation check. If both columns allow NULL or names have normalization rules, align the condition with business logic. Having display_name non-null across all rows still does not prove every writer has stopped writing the old column.

### Phase 5 — Contract: Drop the Old Column

Once nothing uses full_name anymore, create a separate changeset to drop the column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-011-contract-full-name"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
            - columnExists:
                schemaName: app
                tableName: customer
                columnName: display_name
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

**This operation carries data-loss risk**, unlike a direct rename. Before running it, obtain business sign-off, ensure backups/restore capability, and prepare a rollback or forward-fix plan. Do not drop the column immediately after backfilling merely because values match at that instant.

Expand–migrate–contract is not always shorter than a direct rename; it trades deployment complexity for compatibility across multiple application versions.

## 12. Renaming Tables in Zero-Downtime Systems

Renaming a table is harder to make backward-compatible than renaming a column because old and new code may concurrently read/write **two different table names**.

Several options exist:

**Option A — Defer the physical rename.** Rename entities, domain types, and APIs first while keeping physical mappings pointing to app.customer. If the main goal is clarity in Java code, this is often the lowest-risk path. Rename the table later once a maintenance window or verified compatibility solution is available.

**Option B — Compatibility view/alias.** Some DBMS engines allow creating a view or synonym under the old name pointing to the renamed table. This may keep legacy SELECT queries working. However, INSERT/UPDATE/DELETE support through views, INSTEAD OF triggers, locking, permissions, column names, and transaction behavior all depend on the DBMS. Never assume a view can fully substitute for a table for legacy applications.

**Option C — New table and data synchronization.** Create the new table, backfill, synchronize writes bidirectionally or unidirectionally from the primary source, gradually shift readers/writers, then retire the old table. This carries high complexity: primary keys, foreign keys, sequences, indexes, triggers, CDC, replication lag, and conflict resolution must be carefully engineered.

**Option D — Brief write pause and controlled switch.** If the application permits a maintenance window, a direct rename with predictable downtime can be simpler and safer than a complex dual-write architecture.

Option selection depends on SLAs, data volume, consumer count, and operational maturity. Never label an option zero-downtime without testing concurrent execution of versions A and B against a real database.

## 13. Rollback Is More Than Just Renaming Back

With a direct renameTable/renameColumn, the basic rollback may be the inverse rename. However, distinguish four dimensions:

1. **Schema rollback:** restore previous table/column names.
2. **Application rollback:** revert instances using new names back to the version compatible with old names.
3. **Data rollback:** ensure records created or modified during deployment are neither lost nor unreadable.
4. **Integration rollback:** verify BI, batch jobs, ETL, CDC, and external systems use the right names after recovery.

For example, if the new application is live and using app.customer_account, reverting only the table back to app.customer will break the new application. Conversely, rolling back the application before the schema leaves the old version without a customer table to query.

With expand–migrate–contract, rolling back during the expand phase is usually easier while both columns still exist. After the contract phase, dropping the old column makes recovery far harder. A dropColumn rollback cannot magically restore full_name data with just an addColumn statement.

### Pre-Release Rollback Checks

- Identify which code version is compatible with the schema at each milestone.
- Inspect planned rollback SQL using the dry-run/rollback-sql features of your Liquibase version.
- Check permissions, FK/view dependencies, locks, and downtime duration.
- Test rollback in a staging/test database with representative data, not only an empty database.
- Identify the point of **no simple rollback** after deleting data or objects.
- Prepare a forward-fix plan if a technical rollback is no longer viable.

Note that Liquibase rollbacks are tied to changesets and history state. Do not manually reverse a rename via a SQL client without a plan to resynchronize DATABASECHANGELOG.

## 14. Preconditions and Checksums When Renaming

Liquibase identifies a changeset by **ID + AUTHOR + FILENAME**. Once a changeset has run in any environment, never arbitrarily edit its id, author, changelog path, or contents to change into another name. Liquibase uses checksums (MD5SUM in DATABASECHANGELOG) to detect content edits; modifying an executed changeset leads to checksum validation errors.

When you later need another rename from display_name to preferred_name, write a **new changeset**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-001-rename-display-name"
      author: "team-db"
      changes:
        - renameColumn:
            schemaName: app
            tableName: customer_account
            oldColumnName: display_name
            newColumnName: preferred_name
            columnDataType: VARCHAR(150)
~~~

Preconditions like tableExists, columnExists, and not validate assumptions for each rename. However, preconditions do not check all application mappings or rolling-deployment safety. Never use clear-checksums or MARK_RAN as a default shortcut to handle a misapplied rename.

If an environment already has customer_account while DATABASECHANGELOG lacks the corresponding rename changeset, investigate: was the rename executed manually by a DBA, was the baseline wrong, or did the file/id/author change? Never mark it as run before comparing actual state.

## 15. Promoting the Same Changelog Across Environments

A rename changelog promoted through development, staging, and production must preserve the exact reviewed changeset identity and content. However, database state and code rollout timing may vary.

| Environment | What to Verify Before Renaming |
|---|---|
| Development | Test SQL, Hibernate mappings, integration tests, simulate old/new app versions |
| Staging | Test rolling deploy workflow, lock duration, batch schedules, and queries/reports |
| Production | Approve cutover window, backups, observability, DDL permissions, rollback plan |

Environment variables like JDBC URL, schema, and credentials are supplied to Liquibase via CLI or Spring Boot; they do not change the semantics of renameTable. If target schemas differ, use explicitly managed configuration and changelog parameters, and inspect generated SQL before execution.

In multi-instance deployments, **Liquibase startup inside each app instance** can be coordinated via DATABASECHANGELOGLOCK, yet that lock does not guarantee all running instances already use the new mapping. For breaking migrations like direct renames, a dedicated release job or strictly sequenced deployment is usually needed rather than relying purely on startup migrations.

## 16. Pre- and Post-Rename Verification Workflow

Assuming the changelog is configured properly and connected to a test database:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

- **validate:** checks changelog structure and metadata rules the tool can validate.
- **status --verbose:** inspects which changesets are pending given current filters and target DATABASECHANGELOG.
- **update-sql:** inspects the SQL Liquibase plans to generate; pay special attention to schema, old/new names, column types, and DBMS impact.

After review, run update in an authorized environment:

~~~bash
liquibase update
liquibase history
~~~

After deployment, verify at minimum:

1. The new table or column appears in the **exact target schema**.
2. The old table/column is gone, unless intentionally keeping a compatibility layer.
3. Row counts, primary keys, and critical data were not altered unexpectedly.
4. Foreign keys, unique constraints, indexes, views, and dependencies remain functional.
5. DATABASECHANGELOG records the proper id, author, filename, and execution status.
6. The new application can read/write data via both ORM and native SQL.
7. Jobs, reports, CDC, and related consumers have no object-name errors.
8. No relation/table/column not found errors appear in logs.
9. The rollback plan remains viable against the currently running code version.

Example SQL to inspect history:

~~~sql
SELECT ID, AUTHOR, FILENAME, EXECTYPE, DATEEXECUTED, MD5SUM
FROM DATABASECHANGELOG
WHERE ID IN (
    '20261119-001-rename-customer-table',
    '20261119-002-rename-customer-display-name'
)
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

A row in DATABASECHANGELOG proves Liquibase recorded the changeset according to its mechanism; **it does not prove that every application query was updated properly**.

## 17. Common Errors and How to Investigate

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| relation/table customer not found | Old app instances still query the old table after rename | Check instance rollout, native SQL, and jobs; plan compatibility |
| column full_name not found | Mappings or legacy SQL not updated yet | Fix entity mappings/queries; check components outside JPA |
| Hibernate schema validation failed | New entities and database are on different versions | Verify migration/startup ordering and ddl-auto configuration |
| RenameColumn fails even though old column exists | Wrong tableName/schemaName or columnDataType unsuitable for DBMS | Inspect metadata and SQL from update-sql |
| Database has both old and new names | Mid expand phase, out-of-band object, or partial migration | Reconcile history, rollout plan, and establish authoritative state |
| FK works but constraint keeps old name | DBMS does not auto-rename constraints | Decide if explicit constraint rename is needed; inspect metadata |
| Views/batches/reports fail | Dependents reference old names in text/dynamic SQL | Inventory consumers and deploy compatible updates |
| Migration blocked for a long time | DDL lock or long-running active transaction | Inspect locks, choose an appropriate maintenance window/timeout |
| App fails after schema rollback | Code still points to new names | Coordinate application rollback with schema; verify compatible versions |
| Rename changeset re-selected to run | Changed id, author, or filename | Reconcile history keys; never edit DATABASECHANGELOG arbitrarily |
| Backfill missed recent changes | Old writer updated old column after backfill without sync | Harden dual-write/sync, checkpoints, and reconcile before contract |
| Production differs from staging | Differences in DBMS version, schema, data, privileges, or consumers | Use representative test environments and audited deployment configs |

When investigating, distinguish **Liquibase changelog parsing errors**, **connection/privilege errors**, **physical schema errors**, **application mapping errors**, and **version coordination errors**. The same SQL error message can stem from two out-of-sync deployment steps rather than incorrect rename syntax.

## 18. Practice: Verified Renaming and Compatibility Assessment

**Exercise:** A test database has table app.customer with columns id, full_name VARCHAR(150), email. It must be renamed to app.customer_account with column display_name, and a Spring Boot application must be updated.

### Part A — Direct Rename on an Isolated Test Database

1. Inspect initial data, row counts, keys, and indexes.
2. Create two renameTable/renameColumn changesets per Sections 3 and 4 using a master changelog.
3. Run validate and status --verbose.
4. Run update-sql, read the SQL, and confirm old/new tables and columns in the exact schema.
5. Execute update while no test application is actively writing data.
6. Verify schema metadata and row counts after renaming.
7. Update @Table/@Column or SQL accessing the table/column in Spring Boot.
8. Start the application with schema validation enabled and run read/write tests.
9. Test rollback on a **disposable and restorable** database, coordinating with application versions.

### Part B — Simulating Rolling Deployment

Keep two application builds:

- A: knows only table customer and column full_name.
- B: knows only table customer_account and column display_name.

Question: when running a direct rename while A and B both receive traffic, can both keep working? **No.** Each build uses different physical names. You need a maintenance window or a deliberately designed compatibility layer.

Try a less disruptive alternative:

1. Keep table name customer initially.
2. Add nullable column display_name.
3. Deploy a transitional application build with compatible read/write logic and monitor data.
4. Backfill in batches and reconcile data.
5. Switch all readers and writers to display_name.
6. Drop full_name only after verifying no legacy consumers remain.
7. Decide **separately** when and how to rename the customer table.

### Self-Check Questions

- Does RenameTable automatically rename the Java class Customer? **No.** Class names are independent of @Table mappings.
- Does RenameColumn guarantee all native queries update automatically? **No.**
- Can you rely solely on DATABASECHANGELOG to know whether a rolling deploy is safe? **No.** You must audit application consumers.
- Why is a tableExists + not tableExists precondition appropriate? **It explicitly checks initial state and halts on anomalies.**
- Why can dual-write still drift even after a successful backfill? **An older writer may keep updating the old column, causing the two columns to diverge.**
- Why is rolling back after dropColumn harder than rolling back renameColumn? **Data in the dropped column may no longer exist to restore.**

## 19. Design and Review Checklist for Rename Migrations

- [ ] Old/new table and column names, schema, and target DBMS are clearly identified.
- [ ] Column data type and dependencies are verified before writing renameColumn.
- [ ] Appropriate change type (renameTable or renameColumn) is chosen, not confused with create/drop.
- [ ] Preconditions verify the old object exists and the new name does not yet exist.
- [ ] Generated Liquibase SQL has been reviewed for the exact target DBMS/version.
- [ ] DDL locks, transactionality, downtime, and traffic volume are evaluated.
- [ ] Primary keys, foreign keys, indexes, views, triggers, sequences, and permissions are inventoried.
- [ ] JPA entities, @Table/@Column, repositories, native SQL, and batch jobs are audited.
- [ ] APIs, events, reports, ETL, CDC, and all database-dependent services are reviewed.
- [ ] Decided between direct rename with downtime or gradual compatibility strategy.
- [ ] If using expand–migrate–contract, sync, backfill, cutover, and contract phases are designed separately.
- [ ] Tested scenarios with multiple concurrent application versions if rolling deployments are required.
- [ ] Preserved immutability of id, author, filename, and content on released changesets.
- [ ] Tested rollback alongside matching code versions and representative data.
- [ ] Backups, error monitoring, and recovery/forward-fix plans are prepared.
- [ ] Post-update verification checked both DATABASECHANGELOG and actual schema/data.
- [ ] Artifacts/changelogs promoted across environments remain identical to the tested version.

**Conclusion:** Liquibase's renameTable and renameColumn handle the database naming change, yet they cannot by themselves uphold the contract relied upon by applications and integrated systems. To rename safely, design the migration alongside the application rollout plan: use direct renames when synchronized downtime is possible, or use expand–migrate–contract when compatibility across versions must be maintained. Preconditions, checksums, DATABASECHANGELOG, SQL previews, and rollback testing verify each step; dependency and operational assessments determine whether the change is truly safe for production.
