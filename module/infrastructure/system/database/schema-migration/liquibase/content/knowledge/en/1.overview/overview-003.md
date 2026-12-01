# Distinguishing Migrations, ORM Schema Synchronization, and Manual SQL

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to manage schema and data changes with Liquibase, track every deployment, and keep environments consistent. This content belongs to the **Overview** chapter and focuses on three common ways to change a database: versioned migrations, ORM schema synchronization, and running SQL directly.

The key point is that these three approaches differ in **the source of change descriptions, execution timing, auditable history, and level of control**. SQL can appear in all three approaches; the fact that a change is written in SQL does not by itself decide whether it is a migration or a manual operation. What decides it is whether the change is managed as an identified, ordered, and history-tracked deployment step.

## 1. Three Ways to Change a Database

### What Is a Migration?

A migration is an explicitly described database change placed into versioned history and executed in order. A migration can create tables, add columns, change data types, add indexes, modify constraints, or transform existing data.

With Liquibase, changes are declared in a **changelog**. A changelog can use XML, YAML, JSON, or SQL. Each **changeset** is a unit of change identified by **id**, **author**, and changelog file path. Liquibase compares changesets against the history stored in the database to know which steps have already run and which remain pending.

A well-managed migration has the following characteristics:

- Its source lives in version control alongside the application.
- It has a stable identifier and deterministic execution order.
- It is verified before being applied, for example using preconditions and inspecting the planned SQL.
- It has deployment history showing which changes have run on each environment.
- It has a rollback plan or a forward-fix plan if it cannot be safely reversed.

A migration does not have to use Liquibase's declarative change syntax. A changeset can contain raw SQL statements or reference an SQL file. As long as that SQL is placed in a changelog, reviewed, and tracked by Liquibase history, it is still a migration.

### What Is ORM Schema Synchronization?

An ORM maps an application's object model to tables, columns, and relationships in a database. For example, a JPA entity can map to a table, and entity fields map to columns.

Some ORMs can create or update the schema based on entity metadata when the application starts. With Hibernate, common settings are:

- **create**: creates the schema from mappings at startup; may drop existing schema objects before recreating them.
- **create-drop**: creates the schema at startup and drops the Hibernate-managed schema when the application shuts down.
- **update**: attempts to adjust the existing schema to match the mappings.
- **validate**: checks whether mappings are compatible with the current schema without actively modifying the schema.
- **none**: does not instruct Hibernate to create, update, or validate the schema.

This synchronization approach is convenient when experimenting with a new entity in a local environment. However, current mappings do not describe the full history of data transformations. Nor does the ORM know for sure whether an old column can be dropped, how legacy data should be converted, or whether a change is compatible with an application version running in parallel.

In particular, **update** cannot replace a controlled migration plan. Results depend on the ORM, dialect, and current schema state; operations like data conversions, intentional renames, backfills, multi-phase constraints, and zero-downtime deployments usually require dedicated design.

### What Is Manual SQL Execution?

Manual SQL execution is when a person or operational procedure connects directly to a database and runs statements such as **ALTER TABLE**, **CREATE INDEX**, **UPDATE**, or **DELETE**. This may be necessary when handling an incident, fixing special data issues, or performing a DBA operation.

Manual SQL has the advantage of flexibility and exact control over the statement. Risk arises when the statement is run on only one environment, is not stored alongside source code, is not reviewed, or is not recorded in deployment history. When that happens, two environments can end up with different schemas even while running the same application version.

Distinguish between **writing SQL** and **running SQL outside the migration workflow**. An SQL statement inside a Liquibase changeset is a managed change. That same statement run directly on production without updating the changelog can create drift between actual database state and migration history.

## 2. Operational Comparison

| Criterion | Liquibase Migration | ORM Schema Synchronization | Direct SQL Execution |
|---|---|---|---|
| Source of definition | Changelogs and changesets stored in source code | Entity mappings and ORM configuration | SQL scripts or statements supplied by an operator |
| Execution timing | Via deployment command or at application startup if integrated | Typically at application startup | When an operator or operations job explicitly runs it |
| Change ordering | Ordered via changelog and changeset history | Inferred from current mappings | Depends on the operator and runbook |
| History | Recorded by Liquibase in **DATABASECHANGELOG** | ORM does not provide equivalent migration history | No centralized history unless a separate logging mechanism is added |
| Pre-run verification | Can use preconditions, **validate**, and SQL preview | Can validate mappings, but does not replace migration review | Depends on review process and operational tooling |
| Data changes | Can be described and versioned in changesets | Not the primary goal of schema synchronization | Possible, but repeatability and history must be managed manually |
| Best suited for | Controlled changes across multiple environments | Local experimentation; validating mappings at application startup | Controlled and documented incidents or special operational tasks |

In a system that must deploy repeatably across development, test, staging, and production, the changelog is normally the source of truth for schema changes. The ORM can continue handling data mapping and compatibility validation. Direct SQL can still be used in operational scenarios, provided there is a process to bring that change back into managed history.

## 3. How Does Liquibase Turn Changes into Auditable History?

A changelog usually has a master file that loads child files. For example, the master file can include change groups organized by feature or release version. Organization should guarantee clear ordering and easy review; avoid renaming or moving files that have already been deployed if doing so alters the identifier Liquibase uses to recognize changesets.

Example of a table-creation changeset:

~~~xml
<changeSet id="001-create-customer" author="team">
    <preConditions onFail="HALT">
        <not>
            <tableExists tableName="customer"/>
        </not>
    </preConditions>

    <createTable tableName="customer">
        <column name="id" type="bigint" autoIncrement="true">
            <constraints primaryKey="true" nullable="false"/>
        </column>
        <column name="email" type="varchar(255)">
            <constraints nullable="false"/>
        </column>
        <column name="created_at" type="timestamp"/>
    </createTable>

    <rollback>
        <dropTable tableName="customer"/>
    </rollback>
</changeSet>
~~~

The next changeset can add a column:

~~~xml
<changeSet id="002-add-customer-status" author="team">
    <preConditions onFail="HALT">
        <tableExists tableName="customer"/>
        <not>
            <columnExists tableName="customer" columnName="status"/>
        </not>
    </preConditions>

    <addColumn tableName="customer">
        <column name="status" type="varchar(30)"/>
    </addColumn>

    <rollback>
        <dropColumn tableName="customer" columnName="status"/>
    </rollback>
</changeSet>
~~~

These snippets illustrate changeset structure; exact data types, auto-increment behavior, and syntax must be verified against the target DBMS. A rollback that drops a table or column can destroy data written after the migration, so rollback must never be assumed safe by default.

When running **liquibase update**, Liquibase reads the changelog, checks which changesets are already recorded, and executes the missing ones. Two key metadata tables are:

- **DATABASECHANGELOG**: records executed changesets, including ID, author, filename, timestamp, execution order, execution type, and checksum.
- **DATABASECHANGELOGLOCK**: manages a lock to prevent multiple Liquibase processes from updating the schema concurrently on the same database.

**DATABASECHANGELOG** is the deployment history inside the database; the changelog stored in version control remains the place where desired changes are defined. Having only metadata in the database without the corresponding changelog makes reproducing and reviewing history difficult.

### Checksums and the Rule Against Editing Executed Migrations

Liquibase computes a checksum for a changeset and stores that value in **DATABASECHANGELOG**. When an already-deployed changeset's content is modified, the recomputed checksum may differ from the stored checksum. Liquibase detects the change and usually halts with a checksum error to prevent silently altering the meaning of history.

Safe working rules:

1. If a changeset has not run in any shared environment, it may be edited following the code review process.
2. If a changeset has already run in a shared environment, create a new changeset to fix or extend behavior.
3. Do not delete and recreate an old changeset merely to make the update command pass.
4. Use **validCheckSum**, **clear-checksums**, or **runOnChange** only when you understand the full impact and have a specific reason.

**runOnChange** is suitable for certain objects whose definitions are meant to be replaced, such as views or stored procedures. It is not the default way to rewrite regular structural migrations. Clearing checksums or accepting new checksums does not by itself prove that the schema and data are correct.

## 4. Preconditions Help Verify Assumptions Before Changes

Preconditions are conditions that Liquibase evaluates before running a changelog or changeset. They help detect when a database is not in the state expected by the migration. For example:

- **tableExists**: whether the target table exists.
- **columnExists**: whether the target column exists.
- **indexExists**: whether the index exists.
- **sqlCheck**: runs a verification query and compares the result against an expected value.
- **dbms**: restricts a change to a specific database management system.

Conditions can be combined with **and**, **or**, and **not**. For example, before adding a column, check that the table exists and the column does not yet exist. When a condition evaluates to false or cannot be evaluated, Liquibase can act according to **onFail** or **onError**, such as **HALT**, **CONTINUE**, **MARK_RAN**, or **WARN**, depending on configuration and outcome type.

Distinguish between:

- **onFail**: the precondition was evaluated successfully, but it was not satisfied.
- **onError**: an error occurred while evaluating the precondition, such as a query failing to execute.

**HALT** stops the process so an operator can intervene. **CONTINUE** skips the changeset in the current run so it can be re-evaluated on the next run. **MARK_RAN** records the changeset as having run even though its change body was not executed. Therefore, use **MARK_RAN** only when database state has been independently verified to equal the outcome the changeset is meant to produce. **WARN** logs a warning according to Liquibase's behavior, but must not be mistaken for having fixed an invalid state.

Preconditions do not replace data and constraint checks. For example, **tableExists** only confirms the table is present; it does not prove the table has all expected columns, right data types, proper foreign keys, or valid data.

## 5. How Should the ORM Coordinate with Liquibase?

When Liquibase owns schema changes, the ORM should be configured not to modify the schema on its own. With Spring Boot and Hibernate, common settings are **validate** or **none**:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.xml
    enabled: true
~~~

In this example, Liquibase executes the changelog when Spring Boot starts; Hibernate validates mappings against the current schema. You can use **none** if schema validation is performed in another step. Verify exact configuration according to your Spring Boot, Hibernate, database versions, and project deployment model.

Never allow Hibernate **update** and Liquibase to alter the same schema together. Two mechanisms can leave the database in an inexplicable state: part of the changes come from the changelog, and the rest come from mappings. When failures happen, Liquibase history no longer reflects actual state.

If the system runs multiple application replicas, having every replica run migrations at startup can increase wait time and make deployments harder to predict. **DATABASECHANGELOGLOCK** serializes updates, yet a pipeline with a dedicated migration step is usually easier to observe and control. When the pipeline owns migrations, application process configuration must avoid running migrations unintentionally, such as disabling **spring.liquibase.enabled** in the appropriate application profile while the migration job remains configured to run Liquibase.

## 6. When Is Direct SQL Needed, and How Do You Prevent Environment Drift?

Some SQL operations are hard to express using built-in change types, require database-specific features, or are needed for incident response. Liquibase lets you embed SQL inside a changeset:

~~~xml
<changeSet id="003-backfill-customer-status" author="team">
    <preConditions onFail="HALT">
        <tableExists tableName="customer"/>
        <columnExists tableName="customer" columnName="status"/>
    </preConditions>

    <sql>
        UPDATE customer
        SET status = 'PENDING'
        WHERE status IS NULL;
    </sql>
</changeSet>
~~~

This is still a migration because the SQL statement is identified, reviewed, and recorded in Liquibase history. For complex statements, **sqlFile** can store SQL in a separate file referenced from the changelog. That file must also be managed alongside source code with a stable path.

If you are forced to run direct SQL on production to handle an incident, record at a minimum:

- Affected database, schema, table, and record scope.
- Reason, executor, timestamp, and related ticket or approval record.
- Exact statement executed, affected row count, and verification results.
- Rollback method or forward-fix plan.

After an emergency operation, reconcile actual schema and data against the changelog. If the change must persist long term, create a changeset reflecting the desired state and handle history synchronization through a controlled process. Never run a dummy changeset just to mark completion without proving the database is actually in the corresponding state.

For large data migrations, consider table lock duration, transaction size, database load, and resumability. A massive **UPDATE** inside a changeset can create a long-running transaction or impact the application. When needed, split backfills into batches or monitored operational jobs; clearly document how the job resumes after failure and how to check remaining records.

## 7. Multi-Environment Deployment Workflow

To bring development, test, staging, and production to the same state, deploy the exact same reviewed changelog. Environments differ in URL, credentials, privileges, and data; do not manually edit migration content per environment.

A practical workflow:

1. **Define changes and compatibility scope.** Clarify tables/columns/constraints to change, existing data, whether older application versions are still running, and potential table locks.
2. **Create a new changeset.** Use a stable **id** and **author**, add preconditions for critical assumptions, and define a rollback if safely reversible.
3. **Verify the changelog.** Run **liquibase validate** to check changelog structure and references; use **liquibase update-sql** to inspect the SQL Liquibase plans to execute. Neither step replaces testing against a compatible database.
4. **Test on a disposable database or test environment.** Run the migration, check schema, data, indexes, and constraints; start the application to verify mappings and business behavior.
5. **Promote the same artifact across environments.** Do not modify changesets after deploying to the first environment. Track **DATABASECHANGELOG** to confirm where changesets have run.
6. **Deploy the application and observe.** Monitor migration logs, query errors, execution duration, locks, performance, and affected business flows.
7. **Record release milestones.** You can use tags or release metadata to link database state to the application version and rollback plan.

Connection configurations and credentials should be injected via environment variables or a secret store. Never put database passwords into changelogs or commit them to the repository. When using Liquibase in CI/CD, the migration account needs the privileges required for the planned changes; the application runtime account can be granted narrower privileges.

### Compatible Changes During Rolling Application Deployments

Suppose you need to replace the **full_name** column with **display_name**. Dropping the old column at the exact moment the new application deploys can break older running application instances. A safer approach is to deploy in phases:

1. **Expand:** add **display_name** in a compatible way, usually nullable or with a suitable default value. The old application continues working.
2. **Migrate:** deploy the application able to read both old and new data; write new data according to the chosen strategy. Backfill legacy data in batches if the table is large.
3. **Verify:** check how many records still lack **display_name**, verify data consistency, and confirm no application version still depends on the old column.
4. **Contract:** in a later release, add necessary constraints and only then drop **full_name** once certain no consumers still use it.

This approach increases deployment steps, but lowers the risk of a schema change breaking a running application version. Not every change needs all four phases; pick the level appropriate for your data scale and deployment strategy.

## 8. Rollback and the Forward-Fix Option

Rollback returns the database to its state prior to one or more changesets, though rollback capability depends on change type. Liquibase can auto-generate rollbacks for certain change types; for custom SQL or data transformations, define explicit rollbacks whenever possible.

For instance, adding a nullable column can normally be rolled back by dropping the column. However, if the application has already written data into that column, dropping it will lose data. Similarly, rolling back a backfill by resetting all values to null can destroy valid values updated by users after the migration.

Before rolling back, answer:

- Which environments has the changeset run on, and have subsequent changes occurred?
- Will rolling back lose data or break a running application version?
- Do subsequent changesets depend on this change?
- Has rollback been tested on a representative copy of the data?
- Do we have backups, point-in-time recovery, or a forward-fix option?

Liquibase commands such as **rollback-count**, **rollback**, and SQL rollback preview modes can support the workflow, though exact syntax depends on CLI version and project setup. Inspect rollback SQL before executing on shared environments. When data cannot be reversed safely, a forward-fix changeset is usually better than trying to restore the old state.

## 9. End-to-End Example: Adding Customer Status

Suppose the **customer** table already holds data and the application needs a **status** column.

- With ORM **update**, Hibernate may try to add the column from the new entity, but produces no clear migration history and does not properly solve assigning status to existing records.
- With direct SQL, an operator can add the column and backfill quickly, yet other environments will not automatically know to run those two steps if the statements are unmanaged.
- With Liquibase, the change is split into ordered changesets: add a nullable column; backfill data; and only after verification apply the required constraint or default.

A sample plan:

| Phase | Change | Verification |
|---|---|---|
| 1. Expand | Changeset adds nullable **customer.status** | Column exists, old application still queries successfully |
| 2. Migrate | Changeset or job backfills status for existing records | No in-scope records remain null |
| 3. Application | Application reads and writes **status** | Customer creation and update flows work |
| 4. Contract | Changeset adds **NOT NULL** or appropriate constraint | Data satisfies constraint, no old consumers remain |

The precondition in the backfill step can check that the table and column exist. Before adding **NOT NULL**, verify real data with an appropriate query, for example:

~~~sql
SELECT COUNT(*)
FROM customer
WHERE status IS NULL;
~~~

Proceed to the final step only when the query result and business assumptions are verified. For large tables, evaluate table-scan costs and run backfills in batches rather than defaulting to one massive transaction.

## 10. Common Operational Mistakes

- **Editing an already-deployed changeset:** checksums no longer match or history diverges across environments. Create a new changeset to express the next change.
- **Using ORM update alongside Liquibase:** schema changes outside the changelog. Pick a single source of schema management and set the ORM to the appropriate mode.
- **Using MARK_RAN to bypass errors:** the database may not have reached the expected state even though history marks the changeset as run. Use only after verifying equivalent state.
- **Running direct SQL without tracking:** environments end up with different schemas and future deployments can fail. Bring permanent changes into the changelog or follow a controlled reconciliation process.
- **Rolling back without considering new data:** reversal can wipe out newly created data. Assess impact and test on representative data.
- **Letting multiple replicas own migrations:** startup and deployments become hard to observe. Prefer a controlled migration step in the pipeline or designate a single responsible process.
- **Using overly weak preconditions:** conditions only check table existence without confirming structure or data. Add appropriate conditions and verify results after the migration.

## 11. Selection Principles

Use **Liquibase migrations** for schema and data changes that must be deployed repeatably, reviewed, and traced across environments. Use **ORM schema synchronization** primarily for local experiments or mapping validation; when Liquibase owns the schema, set Hibernate to **validate** or **none**. Use **direct SQL** for special operational tasks when necessary, while recording evidence and reconciling long-term state with the changelog.

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** workflow, the changelog is the reviewable change history; changesets describe each step; preconditions validate assumptions before execution; checksums detect unintended edits; **DATABASECHANGELOG** shows which steps have been deployed; and rollback plus forward-fix procedures handle outcomes that do not go as expected. Combining these elements with ORM checks and CI/CD pipelines keeps schema and data managed consistently as the application evolves across versions.
