# Limitations in Detecting Renames and Business Semantics

## 1. Why Can't Schema Diff Infer Intent on Its Own?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Real-world work also requires verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When comparing two databases, teams often want to know which tables, columns, indexes, or constraints changed. However, **structural differences do not explain business intent on their own**, and changes in business semantics may produce no structural difference at all.

For example, the old schema has table `customer` with column `name`; the new schema has table `client` with column `display_name`. This might be a table and column rename, or it might be a brand-new `client` model that no longer shares the same lifecycle or meaning as the old `customer`. A comparison tool may report the old object as absent in target and the new object as appearing; it lacks sufficient context to assert they are the same logical entity.

The reverse is equally important. Column `status VARCHAR(20)` keeps its name, type, and nullability, yet its value convention changes from `A`/`D` to `ACTIVE`/`DISABLED`. Schema diff may report no difference, even though data and application contracts changed substantially.

This lesson explains the limits of detecting renames and business semantics when using Liquibase `diff` and `diff-changelog`. After this lesson, you will be able to distinguish structural differences from semantic changes, understand reference/target direction, recognize cases where a rename gets represented as drop/create, review auto-generated changelogs, and design migrations that keep data, dependencies, and applications consistent.

## 2. Distinguishing `diff`, `diff-changelog`, and `generate-changelog`

| Command | Purpose | Result |
|---|---|---|
| `diff` | Compare reference database against target database | Report of differing objects within diff scope |
| `diff-changelog` | Generate a changelog describing changes to move target closer to reference | Draft changelog from comparison results |
| `generate-changelog` | Generate a changelog describing the schema of an existing database | Description of current schema state, typically used when onboarding a database to Liquibase |

These commands do not infer business semantics on their own. `diff` helps observe differences; `diff-changelog` assists in drafting migrations; `generate-changelog` describes existing schema state. They do not replace migration design, data testing, or review by someone who understands the domain.

### 2.1. Reference and Target: Comparison Direction Must Be Clear

With common CLI configuration:

- `--reference-url` points to the database treated as the reference state.
- `--url` points to the target database to compare or synchronize toward reference.

Example:

```bash
liquibase \
  --reference-url="$REFERENCE_JDBC_URL" \
  --url="$TARGET_JDBC_URL" \
  diff
```

Supply credentials and drivers via secure configuration; never place secrets directly in commands that could linger in shell history or pipeline logs.

Reports generally classify findings as:

- **Missing in target:** objects present in reference but not found in target.
- **Unexpected in target:** objects present in target but absent from reference.
- **Changed:** compared attributes of the object differ.

Exact section labels and detail levels depend on version, DBMS, and object type. "Missing" only means not found in the target snapshot under current scope; it does not prove the object was intentionally deleted.

### 2.2. `diff-changelog` Does Not Execute Migrations

Example:

```bash
liquibase \
  --reference-url="$REFERENCE_JDBC_URL" \
  --url="$TARGET_JDBC_URL" \
  diff-changelog \
  --changelog-file=build/generated/schema-diff.yaml
```

The command creates a draft changelog to align target with reference for detected differences. It **does not apply the changelog to target**. The generated file must be reviewed, version-controlled, and validated before running `update`.

If output proposes `dropTable` for the old table and `createTable` for the new table, never run it immediately just because the end structure looks right. If what is actually needed is a rename, drop/create can wipe data and break dependencies.

### 2.3. `generate-changelog` Does Not Reconstruct History

`generate-changelog` describes the schema at capture time. It neither reconstructs the exact steps that brought the database from its initial state to today, nor infers who renamed an object or why business rules changed.

When onboarding an existing database into Liquibase, design baselining and history synchronization separately. A changelog generated from the current schema is not proof that other environments ran identical migrations.

## 3. What Does Schema Diff See?

Depending on DBMS, driver, Liquibase version, and supported diff types, the tool can compare object groups such as:

- Catalogs, schemas, and tables.
- Columns, datatypes, nullability, and defaults.
- Primary keys, foreign keys, unique constraints, and check constraints.
- Indexes.
- Views and certain SQL objects like sequences, procedures, or triggers when supported.
- Additional groups depending on extensions/edition and configuration.

You can narrow scope via diff-type flags, for example:

```bash
liquibase \
  --reference-url="$REFERENCE_JDBC_URL" \
  --url="$TARGET_JDBC_URL" \
  --diff-types=tables,columns,primarykeys,foreignkeys,indexes,views \
  diff
```

Verify exact diff-type lists and option syntax against your Liquibase version. Excluding a group from diff only means that group is omitted from this comparison; **it does not mean that group has no differences**.

### 3.1. Diff Depends on Snapshot Metadata

Liquibase reads metadata from both databases to build object snapshots. Results can be affected by:

- Which schemas/objects the connecting account has permission to see.
- Default schema, schema/catalog, and search path.
- Case rules, quoted identifiers, and case-sensitive names.
- DBMS, JDBC driver, Liquibase, and extension versions.
- Supported or filtered object types.
- Differences in how defaults, datatypes, or metadata are represented across DBMSs.

If the reference account cannot see a view, the report may show that view as missing even though it exists. Before concluding drift, verify metadata privileges and connection configuration on both sides.

### 3.2. Schema Diff Does Not Validate Data Meaning

Schema diff does not prove by itself that:

- Every row of data carries the same meaning.
- Status values were converted properly.
- Order totals, counts, or business relationships are preserved.
- Two columns of the same type share the same unit of measure or convention.
- Applications and APIs interpret the data identically.

Some data comparison capabilities may depend on edition, extensions, or dedicated tools. Even with data comparison, interpreting business meaning still requires domain rules and verification.

## 4. Why Is It Hard for Tools to Conclude an Object Was Renamed?

To detect a rename reliably, a tool must know the before and after objects represent the same logical entity. Yet schemas primarily supply names, types, attributes, constraints, and relationships. They do not store full intent such as:

- "This table was renamed due to new business terminology."
- "Both columns hold customer IDs, even though names and types differ."
- "The old column was dropped because data was split across two new columns."
- "The new table is a different aggregate, not a rename of the old table."
- "Old values need conversion via a business mapping."

Table `customer` disappearing while `client` appears might be a rename; it might also be dropping a test table and creating an independent table. Structural similarity is only a clue for human investigation, not proof.

**Never assume `diff` or `diff-changelog` always detects renames according to business intent.** Treat them as structural difference finders. Whenever results hint at a rename, verify using keys, data, dependencies, migration history, and domain requirements.

### 4.1. Renames Can Appear as Missing and Unexpected

Example:

```text
Reference:
  table: client
  columns: id, display_name

Target:
  table: customer
  columns: id, name
```

The report may show table `client` as missing and table `customer` as unexpected; at the column level, differing names can likewise surface as object differences. Exact representation depends on snapshot and diff types.

If `diff-changelog` emits drop/create, that is a proposal based on detected structural differences. It may be right if you want to replace the object; it may destroy data if a rename was intended.

### 4.2. Identical Structure Does Not Prove Identical Semantics

Two tables with identical column counts, datatypes, and primary keys might be rename candidates. They might also hold two independent sets of entities. Conversely, a rename accompanied by a type change, column split, or key change may no longer look structurally similar.

Never build an automated rule saying "if structures match, rename." You need mapping and confirmation from the domain owner.

## 5. Gathering Evidence Before Concluding a Rename

When a report shows one missing object and one unexpected object, cross-check multiple sources:

| Evidence | Question | Verification Value |
|---|---|---|
| Primary key | Do both objects share the same identifier key or key mapping? | Hints at relationship, insufficient alone |
| Data | Do row counts, values, distributions, and sample rows match rules? | Detects lost or altered data |
| Foreign keys | How do legacy references transition to the new object? | Catches missed dependencies |
| Indexes/constraints | Are constraints preserved properly or intentionally altered? | Evaluates integrity and performance |
| Views/procedures/triggers | Which SQL objects depend on the old name? | Identifies impact beyond the table |
| Application | Have entities, repositories, native SQL, APIs, and batch jobs renamed? | Confirms consumers |
| Migration history | Is there a reviewed rename changeset or domain decision? | Traces intent |
| Business owner | Does the new object share the same meaning, lifecycle, and ownership? | Confirms semantic identity |

A mapping can be documented explicitly:

```text
customer.name  -> client.display_name
customer.id    -> client.id
customer       -> client

Rules:
- Preserve data and keys.
- Physical rename only.
- Do not change the meaning of names or values.
```

If only partial data moves, or the new table consolidates multiple sources, this is no longer a pure rename. Design a dedicated data migration with mapping, exception handling, and reconciliation.

## 6. Distinguishing Rename, Drop/Create, and Model Redesign

| Case | Indicator | Migration Approach to Consider |
|---|---|---|
| Pure rename | Same entity, same data, physical name change only | Explicit rename change type, check dependencies |
| Intentional drop/create | Old object end-of-life, new object independent | Planned drop/create, backup and data migration if needed |
| Split one table into many | Old data distributed across multiple entities | Expand, mapping, backfill, and contract |
| Merge multiple tables | Multiple sources consolidated into one model | Merge rules, key conflict handling, and provenance |
| Rename with type change | Name and representation change together | Ordered rename/modify type, verify CAST and consumers |
| Semantic change keeping schema | Same structure, changed semantics | Data migration, contract versioning, domain testing |

For instance, `customer.name` previously stored legal names, whereas `client.display_name` stores custom display names. Both columns might hold similar strings in current data yet mean different things. Using rename instead of mapping will cause data to be misinterpreted.

## 7. Writing Explicit Renames in Liquibase

Once confirmed that the change is strictly a rename and supported by the DBMS, express intent with the appropriate change type rather than accepting auto-generated drop/create.

### 7.1. Renaming a Table

YAML example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 040-rename-customer-to-client
      author: schema-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - renameTable:
            oldTableName: customer
            newTableName: client
      rollback:
        - renameTable:
            oldTableName: client
            newTableName: customer
```

Rollback can work cleanly if no other object claims the old name and no intervening migration creates conflicts. Declare schema/catalog when the project does not use the default schema, and verify object names on the target DBMS.

### 7.2. Renaming a Column

```yaml
databaseChangeLog:
  - changeSet:
      id: 041-rename-customer-name
      author: schema-team
      preConditions:
        - onFail: HALT
        - columnExists:
            tableName: client
            columnName: name
      changes:
        - renameColumn:
            tableName: client
            oldColumnName: name
            newColumnName: display_name
            columnDataType: varchar(200)
      rollback:
        - renameColumn:
            tableName: client
            oldColumnName: display_name
            newColumnName: name
            columnDataType: varchar(200)
```

`columnDataType` is included in the example to support DBMSs/change types requiring datatype metadata. Confirm required attributes, support, and generated SQL for your Liquibase version. Never copy changelogs verbatim across PostgreSQL, Oracle, MySQL, and SQL Server without testing.

### 7.3. Renaming Does Not Automatically Update Applications

After a physical rename, locate every consumer:

- JPA entities and `@Table`/`@Column` mappings.
- Spring Data repositories, native queries, JPQL, or query builders.
- Stored procedures, triggers, views, and functions.
- Batch jobs, ETL, CDC, BI, and reports.
- API responses, serializers, DTOs, and integration contracts.
- Operational scripts and production support queries.

Liquibase alters the database; it does not update application source code, embedded SQL, or external consumers. Renaming in the database while old code still queries the old name causes runtime failures.

## 8. Reviewing Auto-Generated Changelogs

Suppose `diff-changelog` proposes changes along these lines:

```yaml
databaseChangeLog:
  - changeSet:
      id: generated-1
      author: liquibase
      changes:
        - dropTable:
            tableName: customer

  - changeSet:
      id: generated-2
      author: liquibase
      changes:
        - createTable:
            tableName: client
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: display_name
                  type: varchar(200)
```

This illustrates a proposal that can appear when differences are interpreted as remove/add; it does not claim every Liquibase version emits these exact changes for the same scenario.

Before applying, reviewers must ask:

1. Does table `customer` hold data that must be kept?
2. Does `client` already contain independent data?
3. Do both tables share the same keys and semantics?
4. Are there dependent FKs, indexes, views, triggers, grants, or jobs?
5. Will drop/create lose sequences, identities, permissions, or comments?
6. Can it be replaced with `renameTable` and `renameColumn`?
7. Do older applications need a compatibility window?
8. Does rollback restore actual data or merely recreate an empty table?

If it is a pure rename, convert the proposal into a reviewed rename changeset. If it is a new model, design an explicit data migration rather than using drop/create as a data transfer mechanism.

## 9. Semantic Changes That May Not Appear in Schema Diff

### 9.1. Status Code Convention Changes

Previously:

```text
status VARCHAR(20)
"A" = Active
"D" = Disabled
```

After domain standardization:

```text
status VARCHAR(20)
"ACTIVE"   = active account
"DISABLED" = disabled account
```

Column name and type stay identical. Schema diff may report no differences, yet application and data require migration. You need a mapping table, queries to detect out-of-set codes, conversion rules, and consumer verification.

PostgreSQL mapping example:

```sql
UPDATE customer_account
SET status = CASE status
    WHEN 'A' THEN 'ACTIVE'
    WHEN 'D' THEN 'DISABLED'
END
WHERE status IN ('A', 'D');
```

Before running, confirm no other codes like `P` or `X` exist and understand the business meaning of every value. Never use `ELSE 'ACTIVE'` to coerce unknown data into a valid state.

### 9.2. Columns with Identical Type but Different Units

`weight NUMERIC(10,2)` may store kilograms in one system and pounds in another. Schema diff does not know units. Changing semantics from kg to lb requires scaling values by the conversion factor, updating names/contracts if needed, and verifying boundary values. Updating comments or column names alone is insufficient.

### 9.3. Foreign Keys with Identical Type but Changed Referenced Entity

`customer_id BIGINT` may previously have referenced `customer.id`, and later be reinterpreted as `billing_account.id`. Column type and name may stay unchanged while FKs, data, and business logic shift. You must map entities, fix constraints, and check for orphans.

### 9.4. Changing the Meaning of NULL or Default

A nullable column may previously have used NULL to mean "unknown," whereas now it means "not applicable." Diff only sees nullability/default and cannot infer how the app interprets it. This is a contract change requiring separate documentation and testing.

## 10. Checking Data and Semantics Outside Schema Diff

When business semantics change, add data-oriented checks:

- Before/after value distributions.
- NULLs, empty strings, and unmapped values.
- Min/max, precision/scale, and measurement units.
- Row counts, duplicates, orphans, and key relationships.
- Reconciliation of totals, counts, statuses, or business metrics.
- Time-series samples and edge cases.
- Comparing API/report outputs between old and new versions.

Example query checking out-of-set statuses:

```sql
SELECT status, COUNT(*) AS row_count
FROM customer_account
WHERE status IS NULL
   OR status NOT IN ('ACTIVE', 'DISABLED')
GROUP BY status
ORDER BY row_count DESC;
```

If `PENDING` is a valid status, add it to the allowed set and define clearly when it occurs. This query is only one piece of data validation; it does not replace schema diff.

### 10.1. Count and Mapping Reconciliation

| Metric | Pre-Migration | Post-Migration | Criterion |
|---|---|---|---|
| Total customers | Measured at source | Measured at target | Exact match or explained delta |
| Unique ID count | Measured at source | Measured at target | No lost or duplicated IDs |
| Status counts by group | Old distribution | New distribution | Matches approved mapping |
| Rows without parent | Orphan count | Orphan count | No increase outside rules |
| NULL values | NULL count | NULL count | Matches new policy |

Do not draw conclusions solely from equal total row counts. Two datasets can have the same row count yet suffer from bad mappings, key collisions, or broken relationships.

## 11. Comparison Setup Must Be Fair and Reproducible

A reliable diff requires reference and target captured under comparable conditions. Standardize:

1. Compatible DBMS and version.
2. JDBC driver and Liquibase version.
3. Catalog, schema, and default schema.
4. Metadata privileges of connecting accounts.
5. Object types being compared.
6. Include/exclude filters and object scope.
7. Snapshot timing, avoiding concurrent DDL changes during comparison.
8. Extensions, collations, custom types, and DBMS-specific metadata.

Example limiting certain object types:

```bash
liquibase \
  --reference-url="$REFERENCE_JDBC_URL" \
  --url="$TARGET_JDBC_URL" \
  --diff-types=tables,columns,primarykeys,foreignkeys,indexes,views \
  diff
```

Option names and type lists can vary by version/edition. If you omit sequences or views, you cannot use that report to conclude those objects have not drifted.

### 11.1. Identical Schema Names and Metadata Privileges

If reference and target both have schema `public` but connecting users have different search paths, snapshotted objects may fail to align. Explicitly specify schemas/catalogs using version-supported properties and inspect snapshot logs.

An account lacking permissions to view metadata can also produce false reports. Verify object visibility on both databases. Use an account with sufficient metadata privileges while adhering to least privilege; superuser is unnecessary by default.

## 12. From Diff to Safe Migration

```text
Choose a reference with clear provenance
                |
                v
Choose target and verify DBMS/schema/permissions
                |
                v
Run diff to detect structural differences
                |
                v
Classify: add / drop / alter / rename candidate / semantic change
                |
                v
Check owners, data, dependencies, applications
                |
                v
Generate diff-changelog if appropriate
                |
                v
Review and refine into changesets with clear intent
                |
                v
validate + update-sql + test on representative DB
                |
                v
Reconcile data and test consumers
                |
                v
Approve and deploy with monitoring
```

Reference must be an approved desired state, not whichever database happens to be newest. Target must be the database receiving migrations. Diff reports must be classified manually; generated changelogs are technical drafts needing review of changeset names, authors, preconditions, rollbacks, and order.

If a rename is involved, write an explicit rename or design an expand–migrate–contract rollout. If semantics change, add data migrations and business validation. SQL previews must be generated against the exact DBMS and configuration close to the deployment target.

## 13. Expand–Migrate–Contract for Compatibility-Breaking Renames

If renaming directly would break older app versions, break the transition into phases:

```text
EXPAND
  add new structure or compatibility view
       |
       v
MIGRATE
  app reads/writes in transitional mode
  backfill and reconcile data
       |
       v
CUTOVER
  switch consumers to new name/semantics
       |
       v
VERIFY
  confirm no legacy consumers remain
       |
       v
CONTRACT
  drop old structure and unused privileges
```

Example moving `customer.name` to `client.display_name`:

1. Add the new structure in a backward-compatible state.
2. Deploy code that reads new data with controlled fallback.
3. Dual-write within the same transaction or a guaranteed sync mechanism.
4. Backfill legacy data and reconcile batch by batch.
5. Switch all consumers to the new name.
6. Stop reading/writing the old name.
7. Drop the old column/table in a separate release once criteria are met.

Never assume dual-writes are automatically safe: if both writes are not in the same transaction or retries are not idempotent, data can diverge. You need sync guarantees, logs, checkpoints, and a discrepancy-repair process.

For a pure rename, `renameColumn`/`renameTable` can be simpler. When semantics or deep structure change, expand–migrate–contract helps manage the compatibility window.

## 14. Rollback for Renames or Semantic Changes

Rolling back a pure rename can be a reverse rename if no other object took the old name and no intervening DDL caused conflicts. However, if a subsequent migration recreated the old column/table after the rename, reversing it will fail.

With semantic changes, rollback is harder:

- Many-to-one mappings cannot accurately recover original values without storing the source.
- Unit conversions can introduce rounding errors.
- Merging tables can lose provenance unless ID mappings are retained.
- Dropping old columns destroys original representations.
- Consumers that already ingested new data may be incompatible with the old schema.

Rollbacks must be designed alongside the migration. Retain mappings, snapshots, or data backups per policy; know when a forward fix is safer than a rollback. Never write a naive rollback using a reverse rename if data has already been transformed.

## 15. Spring Boot and CI/CD

Spring Boot commonly loads the root changelog from the classpath:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

In CI/CD, gates can be structured as:

1. Build artifact containing changelogs and supporting SQL files.
2. Provision a reference database from an approved state or version-locked standard database.
3. Connect to target using an account with appropriate metadata privileges.
4. Run `diff` and archive the report.
5. Classify missing/unexpected/changed items, flagging rename candidates and semantic changes.
6. Generate `diff-changelog` if helpful; never auto-execute the generated changelog.
7. Review/refine into explicit changesets, including preconditions and rollbacks.
8. Run `validate` and `update-sql` against a representative DBMS.
9. Test data migration alongside old/new application versions.
10. Deploy, verify `DATABASECHANGELOG`, and reconcile data/schema.

If the application runs Liquibase automatically at startup, align with the pipeline so two owners never compete over migrations. `DATABASECHANGELOGLOCK` coordinates concurrent Liquibase processes, yet it does not resolve semantic mismatches or guarantee rename compatibility across all application instances.

### 15.1. Protecting Connection Credentials

Use environment variables or a secret store for URLs/credentials. Never put passwords into generated files, diff reports, or artifact logs. Diff output can reveal internal schema, table, column, and object names; restrict sharing to systems with appropriate access controls.

## 16. Common Pitfalls

| Symptom | Cause | Appropriate Action |
|---|---|---|
| Rename generated as drop/create | Diff does not know domain intent | Review data/dependencies; replace with explicit rename if valid |
| Two columns have same type but different meanings | Structural diff does not describe units or semantics | Data mapping, contracts, and business tests |
| Diff reports object missing yet it exists | Missing metadata permissions, different schema/default schema, or filters | Check snapshot/config/permissions |
| Diff reports no status change | Column structure unchanged; only business values changed | Data quality queries and data migration |
| `diff-changelog` emits destructive SQL | Generated changelog represents delta via drop/create | Never execute directly; rewrite into proper migration |
| Rename succeeds but application fails | Code, views, procedures, or jobs still use old name | Audit consumers, compatible rollout |
| Schema diff is clean yet data is wrong | Missing data mapping/semantic validation | Reconcile values, totals, NULLs, duplicates, and orphans |
| Staging and production diffs vary | Different history, DBMS, schemas, filters, or drift | Compare each target and confirm exact baseline |
| Generated changelog is huge or messy | Differing snapshots or overly broad diff scope | Scope object/types and review reference |
| Column rename breaks grants/views/functions | Unmanaged DBMS-specific dependencies | Build dependency inventory, test SQL and privileges |

Never solve problems by repeatedly running `diff-changelog` until the report shows zero differences. The goal is bringing target to the desired state without corrupting data or contracts—not making the tool report clean at any cost.

## 17. Hands-On Exercise: Classifying Renames and Semantic Changes

**Context:** the reference database has table `client(id, display_name, status_code)`; the target database has table `customer(id, name, status)`. Both tables have similar row counts and the same primary key type. Practice on lab databases, never production.

1. Run `diff` with explicit reference/target; save the missing/unexpected/changed report.
2. Verify schemas, permissions, DBMS, diff types, and versions.
3. Classify `customer` → `client` as a rename candidate; `name` → `display_name` as a possible rename or semantic change; `status` → `status_code` as a potential value-convention change.
4. Compare keys, sample data, FKs, indexes, views, consumers, and domain requirements.
5. Generate `diff-changelog` and review drop/create/rename/alter changes. Do not execute the auto-generated file.
6. If a pure rename, write rename changesets and reverse rollbacks. If status conventions changed, add mappings, preconditions, backfills, and verification.
7. If consumers require a transition window, design expand–migrate–contract.
8. Run `validate`, `update-sql`, test on a lab database with representative data, and reconcile row counts/keys/values.
9. Test rollback or forward fix per design.

**Completion criteria:** able to explain why diff alone cannot conclude a rename; documented mapping and business evidence; generated changelog reviewed; zero data loss or broken consumers.

## 18. Schema Diff Review Checklist

- [ ] Reference is an approved desired state with verified provenance.
- [ ] Target is the exact database/schema under comparison.
- [ ] DBMS, driver, Liquibase version, schema/catalog, and metadata privileges confirmed.
- [ ] Diff types and include/exclude scope explicitly documented; no conclusions drawn about excluded objects.
- [ ] Missing/unexpected/changed report read in the right `reference → target` direction.
- [ ] Every rename candidate has mapping and domain confirmation, not just structural similarity.
- [ ] Generated drop/create reviewed to avoid deleting data when a rename is actually required.
- [ ] Semantic changes verified separately via data queries, mappings, reconciliation, and consumer tests.
- [ ] Dependencies across FKs, indexes, views, triggers, procedures, grants, and applications reviewed.
- [ ] Final changelog uses stable changeset identities, preconditions, and appropriate rollbacks.
- [ ] Expand–migrate–contract strategy prepared if changes break compatibility.
- [ ] `validate`, `update-sql`, and testing on representative DB passed.
- [ ] Post-deployment checks verified schema, data, applications, and `DATABASECHANGELOG`.
- [ ] Diff report not used as sole proof of business semantics or data quality.

**Conclusion:** Liquibase schema diff is valuable for detecting structural differences between reference and target, but it cannot infer rename intent or understand domain semantics on its own. Use `diff` to spot clues, `diff-changelog` to draft changes, then review evidence, write explicit rename/data migrations, and verify applications. A sound migration does more than make two schemas look alike; it preserves data, relationships, and business contracts throughout deployment.
