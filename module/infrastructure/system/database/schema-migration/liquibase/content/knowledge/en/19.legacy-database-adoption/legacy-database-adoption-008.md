# Resolving Environment Differences Before Adoption

## 1. Context and Objectives

A long-running system usually has multiple databases serving one application: development, integration testing, staging, and production. Over time, environments may have been provisioned at different dates, upgraded on different schedules, or altered manually by DBAs and operations teams. As a result, despite sharing one product name, they can **differ in schemas, data, permissions, supporting objects, and deployment history**.

When bringing a legacy database under Liquibase management, the first step is never to blindly run `update`. The team must identify the live state of each environment, classify intentional versus unexpected differences, and agree on a canonical state to manage via changelogs. Skipping this step can cause Liquibase to attempt recreating existing tables, mark changeset history inaccurately, or apply unplanned modifications to an environment.

This lesson belongs to the **Legacy Database Adoption** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module focuses on managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on **resolving environment differences before adoption** so teams can bring a legacy system into a repeatable, traceable migration workflow.

After this lesson, you should be able to:

1. Inventory databases, schemas, DBMS versions, extensions, permissions, and history across every environment.
2. Distinguish designed differences, data differences, schema drift, and undocumented manual changes.
3. Compare databases using snapshot/`diff` and verify results rather than trusting environment names.
4. Select an intentional baseline, author an appropriate changelog, and verify contents before syncing history.
5. Apply the distinct roles of `generate-changelog`, `diff-changelog`, `changelogSync`, and `update`.
6. Standardize dev/test/staging/production without deleting data or marking changesets in the wrong state.
7. Integrate the adoption process into CI/CD with approvals, verification, and recovery plans.

## 2. Why Do Environments Often Differ?

A difference can arise for many reasons. Not every difference is a defect; nor should every seemingly plausible difference be kept.

| Source of Difference | Example | Adoption Risk |
|---|---|---|
| Initialized at different times | Test has a new column, production does not | Baseline changelog may not represent all environments |
| Manual migrations | DBA added an index directly in production | Liquibase history lacks a record of the change |
| Out-of-band hotfixes | Function modified to resolve an incident | Dev/staging may still hold older definitions |
| Different DBMS versions | Staging PostgreSQL is newer than production | Syntax, data types, and supported features may differ |
| Environment-specific config | Tablespaces, schemas, owners, extensions | Some attributes are intentional and should not be forced identical |
| Different data | Test holds synthetic data, production holds real data | Row counts cannot determine schema correctness |
| Different permissions | Production runtime role is tighter than dev | Testing as owner can mask permission failures |
| Recovery operations | Production restored from an older backup | Schema and `DATABASECHANGELOG` may be out of sync |
| Multiple app versions | Rolling deployments leave older instances running | Schema must stay backward-compatible across versions |

The goal of adoption is not to make every database hold identical data or identical operational settings. The goal is to establish **what must be unified for the application to work**, what is allowed to vary by environment, and what must be standardized before Liquibase takes control.

## 3. Classifying Differences Before Deciding to Fix Them

Classify each discrepancy into one of four categories.

### 3.1. Designed Differences

These are intentional differences documented in architecture or configuration:

- Database names and hostnames.
- Per-environment schema names, if the system separates them by design.
- Connection accounts, runtime privileges, and secrets.
- Operational parameters such as tablespaces, storage, and backup policies.
- Contexts/labels or test data restricted to specific environments.

Never create migrations just to swap hostnames, passwords, or business data between environments. Configuration values belong in deployment configuration and proper secret stores.

### 3.2. Data Differences

Dev/test and production data naturally differ. During adoption, distinguish:

- Real business data.
- Mandatory reference data such as statuses, currencies, or catalog codes.
- Demo/fixture data intended solely for testing.
- Anonymized or synthetically generated datasets.
- Ad-hoc data left behind by undocumented manual operations.

Never use schema diff to conclude data across environments must match. If reference data must be compared, define target tables, keys, and comparison rules separately; never export or compare sensitive data carelessly.

### 3.3. Known Schema Drift

Schema drift is a database state diverging from what migration code or an approved baseline describes. Examples:

- Production has an extra index not yet captured in the changelog.
- Staging has a column created by a hotfix.
- A table column had its data type altered manually.
- A constraint was dropped during an incident and never restored.
- Views/functions have differing definitions across environments.

Drift may be a temporary workaround, a valid hotfix needing promotion into source control, or a bug requiring remediation. Always trace origin before reconciling.

### 3.4. Unknown State

If nobody knows who created an object, why special permissions exist, or whether a column is still used by an application, classify it as unknown. Never automatically drop or alter an object merely because it is absent from the current changelog.

A helpful decision table:

| Classification | Decision |
|---|---|
| Designed difference | Retain and document in config/runbooks |
| Environment-specific data | Retain per data policy; manage fixtures/reference data separately |
| Intentional drift | Verify, review, and incorporate into a new changeset or approved baseline |
| Invalid drift | Plan standardization, testing, and recovery |
| Unknown | Investigate to locate owner and evidence before making changes |

## 4. Building an Inventory for Each Environment

Before running any mutating command, compile an inventory table. Use an operational template maintained by your team; never put sensitive details into changelogs.

| Information Group | What to Collect | Why It Matters |
|---|---|---|
| Connection target | Host/cluster, port, database, metadata schema | Prevents comparing or modifying the wrong environment |
| DBMS | Product, version, compatibility level | Determines syntax and feature support |
| Liquibase | CLI/library version, JDBC driver | Ensures consistent changelog processing |
| Schema | Tables, columns, types, defaults, constraints, indexes | Establishes structural state |
| SQL objects | Views, functions, procedures, triggers, sequences, types | Surfaces differences beyond tables |
| Extensions/modules | Installed extensions and versions | Detects DBMS dependencies |
| Security | Owners, roles, grants, RLS, default privileges | Avoids testing with overly broad rights |
| Data | Reference tables, fixtures, data quality | Determines prerequisites for adding constraints/backfills |
| History | `DATABASECHANGELOG`, `DATABASECHANGELOGLOCK` | Reveals whether Liquibase already manages the DB |
| Operations | Backups, restores, replication, maintenance windows | Assesses safe adoption feasibility |

### 4.1. Verifying the Exact Database Before Comparing

An environment name in a pipeline does not prove the JDBC URL targets the right database. On PostgreSQL, a read-only check could be:

~~~sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema,
    current_user AS database_user,
    version() AS database_version;
~~~

This query is a PostgreSQL example only. On other DBMSs, use equivalent metadata functions. Verify host/cluster and infrastructure connection identifiers too, because two different servers can share the same database name.

Never place passwords, tokens, or connection strings containing secrets into inventories, changelogs, logs, or comparison reports.

### 4.2. Inspecting Existing Liquibase History

If a database already has `DATABASECHANGELOG`, determine:

- Which schema holds the history table.
- How changesets are identified by `ID`, `AUTHOR`, and `FILENAME`.
- Whether any checksum mismatches exist.
- Whether any failed execution rows or special statuses exist.
- Whether `DATABASECHANGELOGLOCK` is currently held.
- Whether the current changelog matches the revision of previously deployed artifacts.

Never recreate or wipe history tables just to start adoption "clean." A database with existing Liquibase history must be evaluated as its own source of truth.

## 5. Selecting a Reference Database and Defining the Baseline

A baseline is a milestone describing an accepted schema state to start ongoing migration management. It is not automatically the newest production database, nor necessarily the database with the most objects.

Select the reference database based on:

1. A state confirmed accurate by product owners.
2. Inclusion of valid hotfixes or an explicit list of exceptions.
3. Absence of experimental objects or temporary data.
4. A DBMS version matching the supported environment matrix.
5. Ability to explain and trace the origin of changes.
6. Tested compatibility with the application and dependent objects.

If production contains a necessary hotfix absent from staging, do not ignore it simply because staging was previously picked as the reference. Decide whether the hotfix belongs in the new baseline or must be rolled out in a controlled manner to remaining environments.

### 5.1. A Baseline Is Not a Data Snapshot

A schema baseline generally describes objects and constraints. It does not implicitly contain full production data, personal data, secrets, or runtime state. Different categories require distinct policies:

- DDL: managed via changelogs.
- Reference data: changesets with stable keys and update rules.
- Fixtures/test data: managed per test environment.
- Business data: retained in the database and transformed via controlled migrations when needed.
- Secrets: supplied via a secrets management system.

## 6. Comparing Schemas Across Environments

Liquibase provides database comparison capabilities such as **`diff`** and changelog generation from differences such as **`diff-changelog`**. They help uncover discrepancies, but results must be reviewed by engineers who understand both the schema and the business domain.

At a high level:

- **Reference database**: the canonical state used as the comparison benchmark.
- **Target database**: the database being checked or brought toward the corresponding state.
- **`diff`**: reports differences between reference and target across selected object types.
- **`diff-changelog`**: can generate a changelog describing changes to move target closer to reference, depending on configuration and comparison direction.

**Reference/target direction matters greatly.** Reversing the direction can cause the generated changelog to emit `DROP` or `CREATE` statements opposite to your intent. Before using `diff-changelog`, verify clearly which database is the standard and which is being updated.

### 6.1. Comparison Command Example

CLI syntax depends on Liquibase version and connection configuration. One common form:

~~~bash
liquibase \
  --reference-url="jdbc:postgresql://reference-host:5432/shop" \
  --reference-username=diff_reader \
  --reference-password=<secret-from-secure-store> \
  --url="jdbc:postgresql://target-host:5432/shop" \
  --username=diff_reader \
  --password=<secret-from-secure-store> \
  diff
~~~

This illustrates parameter structure only; never put real secrets in shell history or CI logs. Use your deployment platform's secret injection and check syntax for your running CLI version. Some setups use defaults files, environment variables, or different command flags.

Store diff outputs in review artifacts per organizational policy. If outputs expose internal object names, restrict access appropriately.

### 6.2. `diff` Does Not Prove Everything Matches

A schema diff report does not replace checking:

- Business data.
- Effective permissions via role memberships and `PUBLIC`.
- Application config, secrets, and environment variables.
- Replication or extensions outside snapshot scope.
- Triggers/jobs outside the database.
- SQL compatibility with DBMS versions.
- Performance or locking behavior during deployment.

Use `diff` as a discrepancy-discovery tool, then verify via catalogs/metadata and appropriate tests.

## 7. Reviewing `diff-changelog` Before Applying

Never push an auto-generated changelog to production without review. A diff may generate operations such as:

- `CREATE TABLE`, `ADD COLUMN`, or `CREATE INDEX`.
- `DROP COLUMN`, `DROP TABLE`, or `DROP CONSTRAINT`.
- Data type alterations.
- Recreating views/functions.
- Changing defaults or nullability.
- Changing permissions or dependent objects, if supported by comparison type/tooling.

Operations involving **`DROP`**, type changes, or constraint changes can cause data loss or application outages. Classify each change:

| Diff Category | Review Questions |
|---|---|
| Missing object in target | Is it genuinely needed? Does it have upstream dependencies? |
| Extra object in target | Is it a hotfix, shared object, or experiment? Is dropping permitted? |
| Differing column type/default/nullability | Are there unconvertible values? Which apps depend on it? |
| Differing index | Does it serve a specific workload? Will rebuilding lock the table? |
| Differing view/function | Business logic divergence or merely formatting/definition differences? |
| Differing permissions | Intentional per environment? Who owns the grants? |
| Differing constraints | Does existing data satisfy the constraint? |

Not every discrepancy should be fixed with a single changeset. Some require configuration standardization, some require phased backfills, and some should remain as documented environment exceptions.

## 8. Adoption Strategy for Databases Without Liquibase

If a legacy database **lacks `DATABASECHANGELOG`**, choose how to bring it under management.

A common strategy:

1. Select a reviewed canonical schema state.
2. Author a baseline changelog describing objects within management scope.
3. Verify the changelog on an empty or rebuildable database.
4. Compare each legacy database's schema against the baseline.
5. Standardize required discrepancies or document approved exceptions.
6. On legacy databases already matching the baseline, use an appropriate history-sync mechanism to mark baseline changesets as applied without re-running DDL.
7. On fresh/empty databases, run `update` to actually create objects from the baseline.
8. Once all environments share the same starting point, use only new changesets for future changes.

**`changelogSync`** can be used when the existing database has been verified to match the changesets being marked. It records changesets as executed **without executing their SQL**.

Illustrative command form:

~~~bash
liquibase --defaults-file=liquibase.properties changelog-sync
~~~

Command names may appear in camelCase in some documentation/versions. Verify the exact CLI syntax you are using.

**Never run `changelogSync` on a legacy database just to create `DATABASECHANGELOG`.** If the changelog holds 50 changesets while the database only reflects 45 of those changes, marking all 50 as executed corrupts history and leaves missing objects uncreated.

## 9. Using `generate-changelog` to Capture Existing State

Liquibase can generate a changelog from an existing database schema via **`generate-changelog`**. This can serve as an adoption starting point when no schema source code exists.

Example:

~~~bash
liquibase --defaults-file=liquibase.properties generate-changelog
~~~

Depending on version and configuration, you may need to specify output file, schemas, object types, and filters. Never assume default flags capture every required object or output a production-ready changelog.

### 9.1. Why Review Generated Changelogs?

An auto-generated changelog often requires controlled adjustments because:

- Constraint/index names may be normalized differently.
- DBMS-specific objects may not be fully represented.
- SQL functions/procedures, triggers, extensions, or grants may require separate handling.
- Dependency ordering may need adjustment.
- The changelog may capture environment-specific details unsuitable for a shared baseline.
- Default attributes may vary across DBMS versions.

Do not arbitrarily edit a changelog once used as a baseline and deployed to an environment. Once a baseline is released, treat it as immutable history and use new changesets for future changes.

### 9.2. Baseline Changelog vs. Ongoing Migrations

A structure separating baseline from new migrations:

~~~text
db/changelog/
  db.changelog-master.yaml
  baseline/
    0001-initial-schema.yaml
  changes/
    0002-add-order-status.yaml
    0003-create-order-summary.yaml
~~~

This is an illustrative layout, not a requirement to create files/folders in this lesson. The master changelog includes files in reviewed order. Keep paths/changeset identifiers stable; if moving files post-deploy, evaluate `logicalFilePath` and test history recognition.

## 10. Choosing Between `generate-changelog`, `diff-changelog`, and `changelogSync`

| Tool | Question It Answers | What It Does Not Do |
|---|---|---|
| `generate-changelog` | Which objects in the database's current schema can be represented as a changelog? | Does not prove the schema is right or synchronize environments |
| `diff` | Where do reference and target differ? | Does not modify any database |
| `diff-changelog` | What changes can bring target closer to reference? | Does not decide which changes are business-safe |
| `changelogSync` | Marks eligible changesets as executed in history | Does not execute DDL/DML of marked changesets |
| `update` | Executes eligible pending changesets | Does not resolve drift or non-conforming data on its own |
| `validate` | Checks changelog syntax and certain structural/checksum issues | Does not prove live schema/data are completely accurate |

Pick the tool by state:

- Database unmanaged by Liquibase: inventory, generate/review baseline, `diff`, and choose sync approach.
- Database with existing history: preserve history, verify checksums, compare schemas, and author subsequent changesets.
- Fresh database: run `update` from the tested baseline changelog.
- Database with drift: investigate and reconcile before marking state.
- Database needing history sync after out-of-band changes: use `changelogSync`/`markNextChangeSetRan` only with evidence and an approved process.

## 11. Handling Environments Newer or Older Than the Baseline

Suppose the baseline is confirmed at version **V1**:

| Environment | Observed State | How to Handle |
|---|---|---|
| Dev | V1 + unreviewed experimental change V2 | Exclude experimental change from baseline or promote to an approved changeset |
| Test | V1 | Usable for baseline verification |
| Staging | V1 + valid hotfix V2 | Determine if hotfix becomes a standard changeset; do not discard blindly |
| Production | V1 + one manual index | Trace owner/purpose; decide whether to codify in changelog or keep as documented exception |

Never mechanically pick "the newest database" as the standard. A newer change may be erroneous or solely for temporary debugging. Confirm the **desired product state** with DBAs, application owners, and data stewards.

### 11.1. Environment Missing Changes

If test lacks a changeset already present in production, first verify:

- Does `DATABASECHANGELOG` contain a record?
- Do changelog revision and `FILENAME` match?
- Was the object created manually or by another workflow?
- Was it excluded by a context/label filter?
- Was the database restored from an older backup?

Then run `update` to apply pending changesets if the database genuinely lacks the changes and the changelog executes safely.

### 11.2. Environment with Extra Changes

If production has columns/indexes/views absent from the baseline:

- Locate the commit, ticket, or owner of the change.
- Verify whether the application actively uses it.
- Check dependencies and data.
- If valid, codify it in a new changeset or approved baseline before proceeding.
- If temporary, record an exception with an owner and removal deadline.

Never auto-generate `DROP` changelogs just to make `diff` report two environments as identical.

## 12. Handling Differences in Permissions, Roles, and Owners

Schema diff alone rarely describes effective permissions accurately. Each environment may have distinct login roles, role memberships, default privileges, and RLS policies.

Separate:

- Standard application roles/permission groups.
- Environment-specific login roles and secrets.
- Schema/object owners.
- Least-privilege runtime permissions.
- Migration permissions required for DDL/`GRANT`.
- Explicitly approved special privileges.

On PostgreSQL, permission checks might use `has_schema_privilege` or `has_table_privilege`; on other DBMSs, use corresponding metadata tools. Never compare usernames and assume two environments hold equivalent privileges.

Test environments are frequently granted owner or broad privileges for developer convenience. That does not prove the production runtime role has sufficient privileges. Post-adoption, test with production-like identities, not just superusers.

## 13. Handling Different Extensions and DBMS Versions

Legacy databases may rely on extensions, data types, collations, timezone databases, functions, or features tied to a specific DBMS version. If staging is newer than production, a statement succeeding in staging may be incompatible with production.

Before creating a baseline:

1. Record the DBMS product and version in every environment.
2. Inspect installed extensions/modules and versions.
3. Determine the minimum feature set required by the application.
4. Establish the supported DBMS matrix.
5. Split changesets by `dbms` for vendor-specific SQL.
6. Test migrations on the lowest supported version.
7. Coordinate the sequence of DBMS upgrades versus schema upgrades.

Do not force all environments to install extensions or upgrade DBMSs inside an application changeset if doing so requires admin privileges or carries infrastructure impact. A separate bootstrap step performed by DBAs/Platform teams may be required, after which application changelogs verify presence.

## 14. Legacy Data and Preconditions Before Adding Constraints

Schemas may look nearly identical while data quality differs sharply. Before adding `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, or `CHECK`, run data checks on **every environment**.

Example before adding `UNIQUE` on `email`:

~~~sql
SELECT email, COUNT(*) AS occurrences
FROM app.customer
WHERE email IS NOT NULL
GROUP BY email
HAVING COUNT(*) > 1;
~~~

Example checking NULLs:

~~~sql
SELECT COUNT(*)
FROM app.customer
WHERE customer_code IS NULL;
~~~

Example checking orphaned FKs:

~~~sql
SELECT COUNT(*)
FROM app.order_item AS child
LEFT JOIN app.orders AS parent
  ON parent.order_id = child.order_id
WHERE child.order_id IS NOT NULL
  AND parent.order_id IS NULL;
~~~

These queries are SQL examples requiring adjustment per DBMS and data model. If violation counts differ across environments, you cannot blindly run the same constraint-adding changeset everywhere.

Appropriate workflow:

1. Define the business invariant.
2. Measure violating rows on each database.
3. Design a verifiable cleanup or conversion method.
4. Backfill in batches if data volume is large.
5. Re-verify the condition.
6. Add the constraint in a new changeset.
7. Run post-deployment checks and monitor write errors.

Preconditions such as `sqlCheck` can halt a migration when data fails criteria, but they do not fix duplicate or orphaned rows on their own.

## 15. Separating Environment-Specific Configuration from the Schema Baseline

Never bake environment-only values into a baseline as though they were shared structure. Examples:

- Hostnames, ports, database names.
- Passwords and tokens.
- File storage paths.
- Operational parameters.
- External service endpoints.
- Test-only demo data.

Values legitimately needed inside DDL can be supplied via changelog parameters, provided you enforce allowlists and avoid building SQL from untrusted input. For pure configuration differences, use environment profiles, secrets, and configuration management.

**Contexts and labels** can target changesets to specific environment groups, but never use them to conceal drift. If a schema change is required by the application, ensure it runs across all relevant environments.

## 16. Creating a Shared Baseline for Fresh and Legacy Databases

A common goal is getting fresh databases and legacy databases to arrive at the same state, even though their starting paths differ.

| Database Type | Approach |
|---|---|
| Fresh/empty database | Run `update` to execute the baseline changelog and create objects |
| Legacy database matching baseline | After verification, use `changelogSync` to mark baseline changesets as applied |
| Legacy database missing objects | Author additive or standardizing migrations; never sync as though objects exist |
| Legacy database with extra objects | Investigate drift; decide to keep/fix/drop with approval |
| Database with existing Liquibase history | Continue from existing history after verifying `ID`/author/`FILENAME`/checksum; avoid duplicate baselines |

### 16.1. Mandatory Prerequisites Before `changelogSync`

Before running `changelogSync`, confirm:

- Every changeset to be marked executed corresponds to live state.
- No critical tables, columns, indexes, or functions are missing.
- No unresolved discrepancies would break the application.
- Exact master changelog, exact revision, and exact database are targeted.
- No other Liquibase job is running concurrently.
- Schema evidence and approver sign-off exist.
- The workflow was rehearsed on a representative database copy.

If a baseline contains 100 changesets yet a database matches only 98, never mark all 100 as ran. Split the baseline or fix the state according to a provable plan.

### 16.2. A New Changeset for Post-Baseline Phases

Once all environments are verified at baseline V1, the next change must be a new changeset V2. Never edit the baseline to add a column or alter a deployed constraint.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 0002-add-order-source
      author: platform-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: source_system
                  type: VARCHAR(50)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: orders
            columnName: source_system
~~~

This example assumes the column does not exist yet and can be nullable. If the column is mandatory, design defaults/backfills and application transitions; a `dropColumn` rollback will delete newly written values in that column.

## 17. Schema History Does Not Equal Live Schema State

Post-adoption, a database may hold the exact same `DATABASECHANGELOG` as another environment yet still diverge structurally due to subsequent manual changes. Conversely, two databases can share identical schemas while having different histories because they were initialized differently.

| `DATABASECHANGELOG` | Live Schema | Interpretation |
|---|---|---|
| Identical | Identical | Consistent indicators; still verify permissions/data |
| Identical | Different | Likely out-of-band Liquibase drift or mis-marked history |
| Different | Identical | Likely built via another workflow or unsynced history |
| Different | Different | Full investigation of history and live state required |

Checksums detect changesets modified relative to their current definition, but they do not catch all schema drift. Combine:

- Changelogs stored in Git.
- `DATABASECHANGELOG`.
- Schema diff/snapshots.
- Metadata on permissions and supporting objects.
- Data checks.
- Application tests and critical queries.

Never use `clear-checksums`, `changelogSync`, or manual edits to the history table to mask poorly understood discrepancies.

## 18. Planning Standardization in Phases

An adoption plan can be divided into five phases:

### Phase A — Survey

- Inventory each environment.
- Verify DBMS, version, schemas, owners, and roles.
- Collect `DATABASECHANGELOG` if already present.
- List discrepancies and accountable owners.

### Phase B — Baseline Selection

- Select an approved canonical state.
- Capture snapshots or run `generate-changelog`.
- Review objects and dependency order.
- Separate environment-specific configuration and data.

### Phase C — Classification and Reconciliation

- Identify valid drift, invalid drift, and unknowns.
- Author new changesets for changes needing standardization.
- Clean up or backfill data if needed.
- Verify FKs, permissions, views/functions, and extensions.

### Phase D — History Synchronization

- Fresh databases run `update` from the baseline.
- Matching legacy databases run `changelogSync` per plan.
- Databases with existing history continue from that history after verification.
- Verify checksums and `DATABASECHANGELOG` afterward.

### Phase E — Steady-State Operations

- Apply changes strictly through new changesets.
- Promote the same artifact across environments.
- Run `validate`, `status`, and `update-sql` before releases.
- Verify schema/data post-`update`.
- Monitor drift and retain evidence.

Do not try to squeeze all five phases into one production deployment. You may need a dedicated adoption window, a special release branch, and coordination across DBAs, app engineers, security, and operations.

## 19. Integrating with Spring Boot and CI/CD

When a Spring Boot application uses Liquibase, migrations can execute on startup. During legacy adoption, that can be dangerous if the app auto-runs `update` before the team verifies every environment's state.

Options include:

- Disable auto-migration during the adoption window and use a dedicated Liquibase job.
- Maintain separate profiles for dev/test, staging, and production.
- Supply changelog parameters via controlled configuration.
- Separate migration accounts from runtime accounts.
- Grant production secrets only to approved jobs.
- Enforce a single migration owner per database during any release.

Example Spring Boot config when migrations are orchestrated by a separate job:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

This is merely an illustrative snippet for a production profile where the pipeline owns migrations. If an application is designed to self-migrate at startup, do not disable it carelessly; evaluate readiness, concurrency, and datasource privileges.

### 19.1. Database Adoption Pipeline

1. Verify environment, JDBC URL, host, database, schema, and user.
2. Gather inventory and inspect Liquibase history.
3. Compare reference/target via `diff`.
4. Review `diff-changelog` or generated baseline.
5. Run `validate` and `status`.
6. Test `update` on a copy or representative staging environment.
7. Confirm data, permissions, and supporting objects.
8. Choose `update` or `changelogSync` matching the database state.
9. Run post-checks on `DATABASECHANGELOG`, schema, and application.
10. Archive artifacts, comparison outputs, approvals, and exceptions.

Illustrative CLI commands:

~~~bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status --verbose
liquibase --defaults-file=liquibase.properties diff
liquibase --defaults-file=liquibase.properties diff-changelog
~~~

Option names, reference/target config, and commands may differ by Liquibase version. When running `diff`/`diff-changelog`, verify exact reference and target orientation, and review generated SQL before executing.

## 20. Rollback and Recovery During Adoption

Adopting a legacy database differs from deploying a small changeset on an already-managed system. Prior to standardization, the team may not yet fully grasp all data origins and dependencies. Therefore, **verified backup/restore** is often more critical than a simple YAML rollback.

Before making changes:

- Define RPO/RTO and restore procedures.
- Verify backups can actually restore onto the corresponding environment.
- Archive schema snapshots and history evidence.
- Identify objects with data or dependencies that cannot be recreated.
- Test rollback/forward fixes on a copy.
- Identify the point of no return once the application starts writing under the new structure.

**`changelogSync` is not a rollback**; it marks changesets as executed without running SQL. If synced erroneously, manually deleting `DATABASECHANGELOG` rows is not the default remedy. Inspect schema state and history, and follow an approved reconciliation procedure.

For executed changesets, preserve historical content intact. If database state must be corrected, create a new changeset or restore per runbook. Never use `clear-checksums` to declare a mismatched database valid against a baseline.

## 21. Scenario Example: Three Divergent Environments

An e-commerce system has three databases:

- **dev:** has column `app.orders.source_system` added experimentally by a developer.
- **staging:** has index `ix_orders_created_at` from a tested hotfix.
- **production:** lacks `source_system`, yet has an `active_orders` view with an older definition.

The team wants to bring all three under Liquibase management.

### Step 1. Determine the Meaning of Each Difference

- `source_system`: experimental or an approved product requirement? If unapproved, exclude from baseline.
- `ix_orders_created_at`: valid hotfix or redundant index? Check query plans, owner, and tickets.
- `active_orders`: is the old definition still used by the app? Is a compatible transition required?

### Step 2. Choose an Intentional Baseline

Suppose the team confirms the staging index is needed, `active_orders` needs the updated definition, and `source_system` is not yet released. The baseline must reflect the approved canonical state rather than blindly copying dev or production.

### Step 3. Reconcile

- Remove experimental `source_system` from baseline scope or retain it under an approved temporary exception.
- Include the valid index in the changelog.
- Author a changeset updating the view compatibly.
- Test changes on copies of all three environments.

### Step 4. Sync History

Only databases verified to match the baseline are marked via `changelogSync`. Databases missing objects must be standardized first or follow an appropriate migration sequence. Never mark all changesets as executed merely to make histories look identical.

### Step 5. Post-Verification

Re-compare schemas, permissions, reference data, and application behavior. Document remaining exceptions with owners and resolution deadlines.

## 22. Common Pitfalls During Adoption

| Symptom | Possible Cause | Remediation |
|---|---|---|
| `update` reports table already exists | Ran baseline on unsynced legacy DB or wrong changelog | Verify schema/history; do not drop tables to re-run |
| `changelogSync` finishes yet app lacks column | Marked changeset ran without DB having the change | Investigate history and schema; author reconciliation migration |
| `diff-changelog` generates many `DROP`s | Reversed reference/target or unsuitable baseline | Check comparison direction and review every destructive step |
| `diff` misses permission errors | Comparison scope omits or misrepresents effective grants | Check role memberships, grants, and RLS separately |
| Staging passes yet production hits syntax error | Different DBMS/version or missing extension | Test on the lowest supported version |
| Checksum mismatch after changing paths | `FILENAME`/`logicalFilePath` changed | Restore historical identity and review path rules |
| Fresh database passes yet legacy fails | Legacy data has NULLs/duplicates/orphans | Check data before constraints and backfills |
| Same changelog yet differing schema state | Out-of-band edits or mis-synced history | Compare `DATABASECHANGELOG` against actual schema |
| Production has extra objects | Unrecorded hotfixes or shared objects | Locate owner and decide to keep, codify, or remove |
| Runtime permission errors post-adoption | Test used owner, production uses restricted role | Test with actual runtime role |
| Multiple jobs adopt database simultaneously | Lack of migration coordination | Designate a single owner job; inspect `DATABASECHANGELOGLOCK` |
| Test data leaks into production | Unseparated seeds/contexts or data sources | Separate fixtures, contexts, and data workflows |

## 23. Checklist Before Bringing a Legacy Database into Liquibase

- [ ] Verified exact host/cluster, database, schema, and user for every environment.
- [ ] Recorded DBMS/version, Liquibase/JDBC driver, and extensions.
- [ ] Inspected `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` if already present.
- [ ] Selected an approved reference database with clear rationale.
- [ ] Classified differences as designed, data, valid drift, invalid drift, or unknown.
- [ ] Compared schemas via `diff`/snapshot and verified reference/target orientation.
- [ ] Reviewed changelogs produced by `generate-changelog`/`diff-changelog`.
- [ ] Excluded secrets, business data, and environment-only config from the shared baseline.
- [ ] Checked data for NULLs/duplicates/orphans before adding constraints.
- [ ] Verified permissions/owners/roles using a production-like identity.
- [ ] Clearly identified which legacy databases qualify for `changelogSync` and why.
- [ ] Fresh and legacy databases have separate initialization workflows converging on the same verified baseline.
- [ ] Rehearsed the workflow on a copy or representative staging environment.
- [ ] Prepared backup/restore and rollback/forward-fix plans.
- [ ] Historical changesets remain immutable; post-baseline edits use new changesets.
- [ ] Established a single migration owner in CI/CD and post-deployment verification.
- [ ] Environment exceptions have assigned owners, rationale, and deadlines.

## 24. Conclusion

Resolving environment differences is a foundational step before adopting a legacy database with Liquibase. Teams must **survey every environment, classify drift, pick an approved baseline, compare schemas in the right direction, review generated changelogs, and verify data, permissions, and dependencies** prior to syncing history.

**`generate-changelog`** describes the current schema; **`diff`/`diff-changelog`** detect and express discrepancies; **`changelogSync`** marks pre-existing changesets as applied without running SQL; and **`update`** actually executes pending changesets. Using each tool properly on the verified database prevents recreating objects, mis-marking history, or losing data.

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, a trustworthy adoption workflow gives dev, test, staging, and production a shared, clear governance baseline while preserving valid configuration and data differences. Once the baseline is verified and released, all subsequent changes flow through new changesets, testing, rollback/forward-fix plans, and traceable CI/CD pipelines.
