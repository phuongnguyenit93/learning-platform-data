# Declaration Order, Execution Order, and Dependencies Between Changes

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes through changelogs and changesets. The module overview emphasizes using preconditions, checksums, and deployment history, verifying migrations, rolling back, coordinating multiple environments, and integrating with Spring Boot or CI/CD. These capabilities depend directly on maintaining proper ordering: tables must exist before creating foreign keys, structures must be ready before loading data, and the application must remain compatible with the schema at every deployment stage.

Liquibase executes a changelog in a deterministic sequence. However, the tool does not automatically infer every business relationship between changes. The migration designer must declare a sound order, express prerequisites explicitly, and ensure environment filters do not drop a dependent step.

## 1. Distinguishing Declaration Order, Eligibility Conditions, and Execution Order

These three concepts are related, not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Declaration order | Position of a changelog or changeset in the changelog tree | The table-creation file is included before the foreign-key file |
| Eligibility conditions | Whether a changeset qualifies to execute in the current update run | A PostgreSQL-specific changeset only runs on PostgreSQL; a changeset with context `test` only runs when that context is selected |
| Execution order | Sequence in which Liquibase processes eligible changesets not yet recorded in history | Create customer table, create orders table, then create foreign key |

A changeset declared earlier can still be skipped if excluded by `dbms`, context, label, or precondition. A changeset that has already executed successfully is typically skipped on subsequent `update` runs because Liquibase recorded it in the database. Therefore, when reading a changelog, inspect declaration position, active filters, and deployment history together.

Liquibase processes changesets according to changelog order—it is not a scheduler that automatically builds a dependency graph from table names, column names, or SQL text. If change B requires the outcome of change A, the author must ensure A executes before B and validate that condition when necessary.

## 2. How Liquibase Determines Sequence from the Changelog Tree

### 2.1. Root Changelog and Included Files

A root changelog typically serves as the migration entry point. When encountering `include` directives, Liquibase processes files in the order they appear in the root changelog. Inside each file, changesets are processed in declaration order.

For example, a root changelog might declare:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-create-orders.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-add-orders-customer-fk.yaml
      relativeToChangelogFile: true
```

This sequence clearly expresses three steps: create the `customer` table, create the `orders` table, then create the foreign key from `orders.customer_id` to `customer.id`. For critical dependencies, an explicit `include` list makes the intended order immediately visible right at the root changelog.

If using `includeAll`, Liquibase by default processes discovered files in alphabetical order. Hence, file naming affects execution order. Numeric prefixes such as `001-`, `002-`, `003-` keep the ordering clear and stable. Never rely on file creation or modification timestamps to determine migration order. When ordering is a critical part of the design, an explicit `include` list is usually easier to audit than `includeAll`.

Within a changelog file, changesets are processed in declaration order. Changes inside a single changeset also execute in order of appearance. The `runOrder` attribute with values `first` or `last` can adjust a changeset's execution position in special cases. This is an ordering adjustment tool, not a general-purpose dependency modeling mechanism; use it only when its rationale and impact are documented.

### 2.2. Changesets and Deployment History

The changeset is the unit Liquibase tracks in history. A changeset's identity is defined by the combination of:

- `id`: changeset code assigned by the development team.
- `author`: author or responsible team identifier.
- Changelog path: logical location of the changeset within the changelog system.

Liquibase records executed changesets in the `DATABASECHANGELOG` table, including identity, checksum, timestamp, and execution order. When running `update`, Liquibase reconciles the changelog against this history to find missing changesets. Validly recorded changesets are skipped; new eligible changesets are processed in changelog order.

The `DATABASECHANGELOGLOCK` table coordinates updates to prevent multiple Liquibase processes from modifying the same database simultaneously. This locking mechanism helps when multiple application instances start at almost the same time, yet pipelines should still have a centralized migration step so deployment ordering stays easy to control.

Checksums help Liquibase detect when changeset content has been altered after application. Therefore, do not edit or reorder the contents of changesets already deployed to shared environments or production. When schema or data changes are needed, create a new sequential changeset. When moving or renaming changelog files, consider `logicalFilePath` to preserve the logical identity of changesets that already have history.

## 3. Expressing Dependencies Between Changes

### 3.1. Identifying Prerequisites

One change depends on another when it is only valid after the prior change's outcome exists. Common examples include:

| Subsequent Change | Prerequisite | Appropriate Sequence |
|---|---|---|
| Create foreign key | Both tables and referenced columns exist | Create tables first, add foreign key afterward |
| Load reference data | Target table and target columns exist | Create structure first, insert data afterward |
| Create index | Table and indexed columns exist | Create table/columns first, create index afterward |
| Set column to NOT NULL | Existing data contains no NULL values | Add column, backfill, verify data, then apply NOT NULL |
| Drop old table or column | Application and dependent objects no longer use it | Migrate application, confirm safety, then drop |

These relationships can be modeled as a directed graph. If B requires A, there is an edge A → B. A valid migration sequence must place prerequisite nodes before nodes that depend on them; in graph theory, this is a topological order. If a dependency cycle occurs, break the changes into smaller stages. For example, create both tables first, then add the two mutually referencing foreign keys afterward.

### 3.2. Example: Creating Tables Before Adding a Foreign Key

The first changeset creates the customer table:

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: platform
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: name
                  type: varchar(200)
                  constraints:
                    nullable: false
```

The second changeset creates the orders table with a column holding the customer ID:

```yaml
databaseChangeLog:
  - changeSet:
      id: 002-create-orders
      author: platform
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_id
                  type: bigint
                  constraints:
                    nullable: false
```

The third changeset adds the foreign key. Preconditions verify the required objects and halt the migration if the conditions are not met:

```yaml
databaseChangeLog:
  - changeSet:
      id: 003-add-orders-customer-fk
      author: platform
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - tableExists:
            tableName: orders
        - columnExists:
            tableName: orders
            columnName: customer_id
      changes:
        - addForeignKeyConstraint:
            baseTableName: orders
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_orders_customer
      rollback:
        - dropForeignKeyConstraint:
            baseTableName: orders
            constraintName: fk_orders_customer
```

The three changesets must appear in the right order within the same changelog or be included in the corresponding sequence. Preconditions on the third changeset provide an extra verification layer: they catch a database state that fails prerequisites before attempting to add the foreign key.

Preconditions do not replace changeset ordering. If the customer table-creation changeset was never declared or was skipped by a filter, a precondition will not automatically locate and run that changeset. It only evaluates the current state and applies the configured behavior.

### 3.3. Choosing Behavior When a Precondition Fails

Preconditions can be placed at the changelog or changeset level. For changesets, common choices for `onFail` include:

- `HALT`: stops the update. Appropriate when missing prerequisites make subsequent changes unsafe.
- `CONTINUE`: skips the changeset in the current update; the changeset is not marked as run and can be retried on a future update.
- `MARK_RAN`: records the changeset as run even though its changes were not executed. Use only when the current state is already equivalent to the desired outcome.
- `WARN`: logs a warning and continues according to the configured behavior.

`onError` handles situations where an error occurs while evaluating the precondition, whereas `onFail` handles cases where the condition evaluates cleanly to false. Choose behavior based on data semantics. For example, if the customer table does not yet exist, using `MARK_RAN` on the foreign-key changeset would produce false history: Liquibase would consider the foreign-key step complete even though that relationship does not exist. For mandatory prerequisites, `HALT` is usually the safe choice.

## 4. Environment Filters Can Alter the Set of Executed Changesets

Liquibase can restrict changesets by database, context, or label. This is how changelogs are shared across environments and deployment scenarios, yet filters can also drop a link in a dependency chain.

For example, suppose the table-creation changeset is tagged with context `dev`, while the foreign-key changeset has no context. When running in production with only the production context selected, the table-creation step may be skipped while the foreign-key step remains eligible to run. The result is a failed migration due to a missing table.

When designing filters, ensure that:

1. Changesets creating a prerequisite and changesets consuming that prerequisite have compatible environment scopes.
2. You do not attach contexts or labels exclusively to a foundational step if downstream steps can still run independently.
3. You use the `dbms` attribute when a change is genuinely specific to one database engine.
4. You verify the selected changeset set in each environment using that environment's actual context, label, and database configuration.

The `runAlways` and `runOnChange` attributes also affect whether a changeset re-executes. `runAlways` requests re-execution on every update; `runOnChange` allows re-execution when the checksum changes. They are useful for repeatable objects such as views or stored procedures. Do not use them to work around ordering issues for standard structural migrations, as they change re-execution semantics and can repeat side effects.

## 5. Designing Maintainable, Deployable Migration Sequences

### 5.1. Splitting into Meaningful Steps

Each changeset should represent a change that can be explained, verified, and rolled back. Operations that always belong together can be grouped, but avoid creating overly large changesets containing multiple independent steps. When an error occurs, small changesets make pinpointing the failure and assessing remaining state much easier.

For data changes, a common sequence is:

1. Add the new column in a state compatible with existing data.
2. Deploy application code capable of reading or writing the new structure.
3. Backfill old data in batches if volume is large.
4. Verify row counts and data invariants.
5. Apply constraints such as NOT NULL or UNIQUE once data satisfies the requirement.
6. Drop the old column or structure only after the application no longer depends on it.

This expand-then-contract deployment approach reduces risk when the application and schema are not updated at the exact same instant.

### 5.2. Keeping the Changelog Stable

A changelog with deployment history must be treated as a versioned audit log. Do not reorder already-applied changesets just to make a file look tidier; do not reuse an `id` for a different purpose; do not edit deployed content merely to fix a bug. Add a new changeset to adjust the prior outcome.

With `includeAll`, adding a new file whose name sorts alphabetically ahead of older files shifts declaration positions when reading the full changelog. Liquibase still checks history to skip already-run changesets, yet altering structural order makes documentation harder to follow and increases risk if an environment is out of sync. Use consistent sequential prefixes or switch to explicit `include` directives when tight control is needed.

If a changeset has run in environment A but not yet in environment B, editing or moving the file can cause the two environments to see different identities or checksums. Before altering changelog structure, inspect deployment history across relevant environments and keep logical paths stable.

### 5.3. Paying Attention to Transactions and Error States

By default, Liquibase attempts to execute a changeset inside a transaction when supported by the database management system and operation type. However, DDL rollback support varies across DBMSs. Some DDL statements auto-commit or cannot roll back like ordinary DML operations.

Therefore, do not assume every statement inside a changeset always rolls back atomically on every database. For operations that do not support transactions, break changes into smaller pieces, design safe re-run steps, and maintain a concrete recovery plan. Only set `runInTransaction: false` when there is a clear technical reason; a multi-statement changeset running outside a transaction can leave partial state if a middle statement fails.

## 6. Rollback Follows the Reverse of Deployment Order

When changes have dependencies, rollback must remove dependent elements first. If a migration created the customer table, created the orders table, and then added a foreign key, the logical rollback order drops the foreign key first before dropping the tables. Liquibase rolls back in the reverse order of changesets applied within the rollback scope.

Declare explicit rollbacks for changes that need undoing, especially when Liquibase cannot infer the inverse operation automatically or when data modifications carry business meaning. Example:

```yaml
rollback:
  - delete:
      tableName: feature_flag
      where: key = 'new-checkout'
```

The rollback snippet above is only appropriate if the row was created by that changeset and the `where` condition accurately identifies the data to remove. For user data or irreversible transformations, a technical rollback cannot restore lost information on its own. Consider backups, staging tables, compensating actions, or a dedicated recovery procedure.

Common commands for verification and execution include:

```bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
```

Once migrations are applied, you can run rollback commands suited to your prepared strategy, such as `rollback-count` to undo a number of recent changesets or rolling back to a tag. Verify the target database, tag, and changeset count before executing. Count-based rollback relies on that specific database's actual history; two environments with differing histories may require different rollback counts.

## 7. Coordinating Migration Order with Spring Boot and CI/CD

### 7.1. Spring Boot

When integrating Liquibase into Spring Boot, the `liquibase-core` dependency and changelog configuration allow the application to trigger migrations as configured. Example:

```yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    contexts: production
```

The `change-log` path identifies the root changelog. Contexts must be selected intentionally per environment; if contexts categorize changesets, verify that dependent prerequisite steps remain selected together. Application configuration does not substitute for proper ordering inside the changelog.

In systems with multiple Spring Boot instances, avoid letting every instance become an unpredictable place to trigger migrations. Liquibase provides database-level locking to coordinate concurrent updates, yet a dedicated migration job in the pipeline makes it clear when the schema updates and lets you verify results before scaling out application instances.

### 7.2. CI/CD

A deployment pipeline can be organized in the following sequence:

1. Validate the changelog and configuration using `liquibase validate`.
2. Select the target environment's exact connection settings and filters.
3. Inspect pending changesets using `liquibase status --verbose`.
4. Generate planned SQL using `liquibase update-sql` and review high-impact operations.
5. Run migrations with `liquibase update` inside a controlled deployment step.
6. Confirm history in `DATABASECHANGELOG` and verify critical objects or data.
7. Deploy the application version compatible with the updated schema.
8. Monitor the application and execute the schema contraction phase only when no older version still depends on it.

With multi-version application rollout strategies, migrations should favor backward compatibility in the initial phase. For instance, add a new column before the application starts using it; drop the old column only after every instance has moved to the new structure. This narrows the window where the application reads an unready schema or writes to a dropped structure.

The same changelog suite should be tested and deployed through the same process across environments. Manage environment differences through connection settings and intentional filters, not by manually editing each database's changeset history. Before deploying to production, inspect the planned SQL, assess table locking duration, data volume, rollback capability, and impact on currently running application versions.

## 8. Diagnosing Ordering-Related Errors

| Symptom | Causes to Check | Resolution Approach |
|---|---|---|
| Table or column not found when running changeset | Creating changeset has not run, was filtered out, or appears after the step using it | Check include order, contexts, labels, dbms, and history |
| Foreign key creation fails | Referenced table/column does not exist yet, or existing data violates the relation | Check schema, data, and preconditions before adding constraint |
| A changeset does not run in a specific environment | Changeset is already in history or fails filters/preconditions | Check `DATABASECHANGELOG`, contexts, labels, dbms, and status |
| Checksum mismatch | Content of an already-deployed changeset was modified | Restore historical content or create a new changeset; use `runOnChange` only when intentional |
| Two environments have different states | Differing histories, filters, or changelog versions | Compare history and configuration of each environment before proceeding |
| Migration blocked by lock | Another Liquibase process is running, or a prior run terminated abnormally | Verify active processes and database state before handling the lock |

When investigating, identify the last changeset that succeeded and the first changeset that is pending or failed, then check them against their prerequisites. Never delete history or alter checksums just to make `update` continue; those actions can obscure the true schema state. If the database was modified manually, assess its current state and create a verified synchronization changeset.

## 9. Pre-Deployment Checklist

- [ ] Root changelog points to the right files, and include order clearly expresses dependencies.
- [ ] Files under `includeAll` follow a stable naming convention with deterministic ordering.
- [ ] Each changeset has stable `id`, `author`, and logical path.
- [ ] Object-creating changes precede changes that use those objects.
- [ ] Preconditions check the right conditions and use appropriate `onFail` behavior.
- [ ] Contexts, labels, and dbms do not inadvertently exclude a prerequisite step.
- [ ] Deployed changesets remain untouched; new changes are appended via subsequent changesets.
- [ ] Rollback is considered in reverse order, with a plan for irreversible data changes.
- [ ] Planned SQL has been reviewed via `update-sql` against the target environment.
- [ ] The pipeline runs migrations in a controlled step and verifies history before deploying the application.

Changelog order is the system's deployment contract. When declaration order, eligibility conditions, preconditions, and database history are designed consistently, Liquibase can apply migrations predictably across environments; when dependencies exist, every step has explicit conditions and a rollback path evaluated alongside the forward sequence.
