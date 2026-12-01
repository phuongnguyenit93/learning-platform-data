# Checking the Selected Changeset Set Before Updating

## 1. Goal: Know Exactly What Liquibase Is About to Change

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. An essential requirement before running a migration is **identifying the exact set of changesets Liquibase plans to process against the right database, the right filter configuration, and the right changelog version**.

Asking "How many changesets are in the file?" is not enough. A changelog might contain hundreds of changesets yet a single update run executes only a subset because:

- Some changesets are already recorded in `DATABASECHANGELOG`.
- Some changesets match only specific contexts, labels, or DBMSs.
- `runAlways` may cause an already-executed changeset to run again.
- `runOnChange` may cause a changeset to re-run when its definition changes per checksum rules.
- Preconditions may halt, skip, or mark a changeset according to their policy.
- Some changes are brought in via `include` or `includeAll`; the root changelog path determines which files are actually loaded.

**Expected deliverable before deployment:** the list of changesets scheduled to run, reasons for selection, execution order, planned SQL, affected objects, and any open uncertainties. Performing this verification reduces the risk of updating the wrong environment, missing migrations, or running test data in production.

### 1.1. Distinguishing Three Concepts

| Concept | Meaning | How to Verify? |
|---|---|---|
| **Loaded** changesets | Found by Liquibase when reading the root changelog and included files | Inspect changelog, include/includeAll, and actual paths |
| **Selected / pending** changesets | Satisfy filter conditions and history rules, and are therefore queued for processing in this update run | `status --verbose`, `update-sql`, logs, and configuration analysis |
| **Actually executed** changesets | Statements processed by the DBMS as the outcome of the run | Execution logs, `DATABASECHANGELOG`, and database state checks |

The planned run list is **not** proof that the SQL has already succeeded. Right before or during the update, preconditions, access privileges, locks, data, and DBMS state can still lead to an outcome different from expectations. Therefore, pre-run preview and post-update verification are two distinct steps.

## 2. Changeset Selection Decision Model

You can visualize execution filtering through these logical steps:

```mermaid
flowchart TD
    A["Root changelog and includes"] --> B["Load changesets in order"]
    B --> C{"Matches context, label, DBMS?"}
    C -- "No" --> S["Excluded from this update"]
    C -- "Yes" --> D{"DATABASECHANGELOG history"}
    D -- "Not yet run" --> E["Scheduled for processing"]
    D -- "Already run, default" --> F["Skip"]
    D -- "runAlways / runOnChange applicable" --> E
    E --> G{"Preconditions and DBMS state"}
    G -- "Allowed" --> H["Execute change"]
    G -- "HALT/WARN/CONTINUE/MARK_RAN..." --> I["Handle per policy"]
    H --> J["Record history and outcome"]
    I --> J
```

This diagram is a learning model: internal check ordering and checksum calculation timing can vary across Liquibase versions and changeset types. What matters is that **definitions, filters, history, and runtime conditions together shape the actual change set**.

### 2.1. Inputs That Must Be Fixed Before Previewing

A verification result is meaningful only when all inputs are known:

1. **Root changelog**: which file is passed via `--changelog-file` or `spring.liquibase.change-log`.
2. **Artifact version**: which commit or release contains the changelog and included files.
3. **Target database**: JDBC URL, database/catalog/schema, DBMS version, and connection account.
4. **Filters**: context filter, label filter, DBMS selection, and any execution-limiting flags if used.
5. **Deployed state**: corresponding rows in `DATABASECHANGELOG` and lock state.
6. **Parameter values**: property substitutions used for schema names, tables, SQL statements, or data.
7. **Liquibase version**: option names and detailed behavior can change across CLI or integration versions.

If any significant input changes between preview and update, **re-evaluate the changeset set**. A preview SQL file generated from staging does not prove production will receive the exact same changesets, because history and target DBMS may differ.

## 3. Properly Understanding Context, Label, and DBMS Filters

### 3.1. Context Filter

Contexts group changesets by execution context, such as `dev`, `test`, `prod`, or `backfill`. In modern Liquibase versions, YAML changesets can declare `contextFilter`; the CLI passes contexts via the version-appropriate option (e.g., `--context-filter`). Some older versions use `contexts` for both CLI flags and changelog attributes.

Example:

```yaml
- changeSet:
    id: insert-dev-sample-data
    author: training-team
    contextFilter: "@dev"
    changes:
      - insert:
          tableName: orders
          columns:
            - column:
                name: order_id
                valueNumeric: 9001
            - column:
                name: status
                value: TEST
```

The `@` symbol in a context expression is critical: it requires the corresponding context to be explicitly supplied at runtime. Conversely, with ordinary context expressions, **omitting the context filter can still allow the changeset to be considered for execution**. Thus, never rely on assuming "if we omit `--context-filter=dev`, seed data definitely won't run."

Contexts support logical expressions such as `and`, `or`, `!`, and parentheses in Liquibase syntax; verify version behavior when combining multiple conditions. For sensitive changes, pair filters with DBMS permissions, environment controls, and approval workflows.

### 3.2. Label Filter

Labels typically express purpose or feature groups, such as `performance`, `seed`, or `operations`. Example:

```yaml
- changeSet:
    id: add-orders-status-index
    author: training-team
    labels: performance
    changes:
      - createIndex:
          tableName: orders
          indexName: idx_orders_status
          columns:
            - column:
                name: status
```

A pipeline can select the `performance` label when deploying a performance optimization wave. A label filter is a changeset selection expression; how `and`, `or`, commas, or negation combine must follow Liquibase syntax. Do not assume a comma-separated string means "must have all labels" without verifying semantics.

**Common pitfall:** when no label filter is passed, labeled changesets are not necessarily excluded. Depending on the case, they may be evaluated like ordinary changesets. To strictly enforce running only upon explicit selection, use appropriate filter mechanisms and workflows (including explicit-requirement expressions where supported by your version), and verify via preview.

### 3.3. DBMS Filter

The `dbms` attribute on a changeset restricts supported database management systems:

```yaml
- changeSet:
    id: add-postgresql-special-index
    author: training-team
    dbms: postgresql
    changes:
      - sql:
          sql: >
            CREATE INDEX idx_orders_status_lower
            ON orders (lower(status))
```

On PostgreSQL, this changeset can match; on other DBMSs, the DBMS filter excludes it from the execution set. This example illustrates PostgreSQL syntax only and cannot be used verbatim on Oracle or MySQL. Keep in mind that `dbms` is not a cross-platform SQL translator and does not replace testing with the real driver and database.

### 3.4. Conditions Combine Together

A single changeset can carry all three types of restrictions:

```yaml
- changeSet:
    id: optimize-orders-production
    author: training-team
    contextFilter: "@prod"
    labels: performance
    dbms: postgresql
    changes:
      - createIndex:
          tableName: orders
          indexName: idx_orders_status
          columns:
            - column:
                name: status
```

To be selected in an ordinary update run, the changeset must satisfy all relevant restrictions: matching context, matching label filter if supplied, and DBMS equal to PostgreSQL. Afterward, Liquibase checks changeset history. For a changeset that has already validly run by default, matching filters **does not mean it will run again**.

## 4. Self-Contained Example: Predicting the Selected Changeset Set

Suppose an order management system has the following YAML changelog. The example is built to illustrate always-evaluated changesets, dev-only changesets, PostgreSQL production-only changesets, and repeating changesets:

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-orders
      author: schema-team
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: order_id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: status
                  type: varchar(20)
                  constraints:
                    nullable: false

  - changeSet:
      id: 002-create-marker
      author: schema-team
      changes:
        - createTable:
            tableName: deployment_marker
            columns:
              - column:
                  name: marker_key
                  type: varchar(64)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: last_run_at
                  type: timestamp
        - insert:
            tableName: deployment_marker
            columns:
              - column:
                  name: marker_key
                  value: schema-check

  - changeSet:
      id: 003-seed-dev-orders
      author: schema-team
      contextFilter: "@dev"
      labels: sample-data
      changes:
        - insert:
            tableName: orders
            columns:
              - column:
                  name: order_id
                  valueNumeric: 9001
              - column:
                  name: status
                  value: TEST

  - changeSet:
      id: 004-add-prod-status-index
      author: schema-team
      contextFilter: "@prod"
      labels: performance
      dbms: postgresql
      changes:
        - createIndex:
            tableName: orders
            indexName: idx_orders_status
            columns:
              - column:
                  name: status

  - changeSet:
      id: 005-refresh-deployment-marker
      author: schema-team
      contextFilter: "@prod"
      labels: operations
      runAlways: true
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: deployment_marker
      changes:
        - sql:
            sql: >
              UPDATE deployment_marker
              SET last_run_at = CURRENT_TIMESTAMP
              WHERE marker_key = 'schema-check'
```

### 4.1. Explaining the Structure

- `001` creates the business table `orders`; it has no context, label, or DBMS restrictions.
- `002` creates the operational table `deployment_marker` and inserts the `schema-check` row. This changeset also has no filters.
- `003` adds sample data, requiring explicit `dev` context selection and carrying the `sample-data` label.
- `004` creates an index on production PostgreSQL when `prod` context and the matching label are selected.
- `005` updates the marker row's timestamp whenever `update` selects it; it has `runAlways: true` and a precondition verifying the table exists.

This is a **teaching example**, not a recommended design for complete auditing: a single timestamp does not retain full deployment history. In real systems, verify privileges, transactions, filters, existing data, and rollback handling.

### 4.2. Predictions on a Fresh Database

Suppose each row below applies to an **independent clean database**; all preconditions pass and no errors occur:

| Scenario | Context Filter | Label Filter | DBMS | Expected Selected Changesets |
|---|---|---|---|---|
| Dev | `dev` | `sample-data` | PostgreSQL | `001`, `002`, `003` |
| Prod | `prod` | `performance or operations` | PostgreSQL | `001`, `002`, `004`, `005` |
| Prod different DBMS | `prod` | `performance or operations` | MySQL | `001`, `002`, `005` |
| Test | `test` | `sample-data` | PostgreSQL | `001`, `002` |

This table shows **logical predictions** based on the assumed changelog and chosen filters; in practice, always use `status` and `update-sql` to verify with real Liquibase against the target connection. Item `003` uses `@dev`, so it is not selected when only context `test` is chosen; item `004` requires PostgreSQL. Item `005` is selected for production and will re-run on subsequent updates if it continues to match conditions.

### 4.3. Predictions on an Already-Deployed Database

Suppose production PostgreSQL has already successfully run `001`, `002`, `004`, and `005`. Next time, using the exact same changelog and filters:

- `001`, `002`, and `004` have already been recorded as successful and therefore normally do not re-run.
- `003` does not match context `prod`.
- `005` is selected again due to `runAlways: true`, even though a history record already exists.

Thus, **the executed changeset set can differ even when the changelog file and filters stay identical**, simply because `DATABASECHANGELOG` history state changed. That is why you cannot verify the selected set merely by reading YAML.

## 5. Pre-Update Verification Workflow

Practicing with the Liquibase CLI can follow these steps: **validate syntax and identifiers → inspect pending changesets → inspect planned SQL → reconcile history and environment → approve → update**.

### 5.1. Lock Down Connection and Filters

Example command for a production PostgreSQL environment, using common modern CLI options:

```bash
liquibase   --changelog-file=db/changelog.yaml   --url=jdbc:postgresql://db-prod.example.internal:5432/orders   --context-filter=prod   --label-filter="performance or operations"   validate
```

The connection above uses a fictional address. Credentials must be supplied from your deployment environment's secure store—never embed passwords in commands or Git. Option names, flag positions, and SQL preview commands can differ across versions; confirm with your active Liquibase CLI.

`validate` checks structural aspects and changelog validity per Liquibase's rules, including duplicate changeset identifiers and related checks. **A passing validate does not guarantee** that SQL can execute, permissions suffice, preconditions will pass, or the selected set matches business intent. Therefore, status and SQL checks are still required.

### 5.2. Inspect Undeployed Changesets

With the exact same URL and filters fixed, run `status --verbose`:

```bash
liquibase   --changelog-file=db/changelog.yaml   --url=jdbc:postgresql://db-prod.example.internal:5432/orders   --context-filter=prod   --label-filter="performance or operations"   status --verbose
```

The purpose of `status` is to report changesets needing processing on the connected database. `--verbose` displays identities and extra detail depending on version. Actual output depends on `DATABASECHANGELOG` history, filters, and changeset attributes (such as `runAlways`/`runOnChange`). Do not assume `status` always lists every side effect or DML statement a changeset may produce.

When reading the output, check at least:

- `id` and `author` of each changeset.
- Changelog file containing the changeset, especially when using `includeAll`.
- Count and order of planned changes.
- Changesets that should appear yet are missing.
- Changesets that should have been excluded yet appear.
- Changesets capable of re-running despite existing history.

If `status` reports "no pending changesets," never immediately assume everything is fine: you may be connected to the wrong database, pointing to the wrong root changelog, excluding critical items via context/label filters, or missing a new migration file from the release artifact.

### 5.3. Generate Preview SQL

Run `update-sql` (also called `updateSQL` in older docs or syntax) with **the exact same URL, changelog, and filters**:

```bash
liquibase   --changelog-file=db/changelog.yaml   --url=jdbc:postgresql://db-prod.example.internal:5432/orders   --context-filter=prod   --label-filter="performance or operations"   update-sql
```

The output is the SQL Liquibase plans to execute for updating under the current context. Carefully inspect `CREATE`, `ALTER`, `DROP`, `UPDATE`, `INSERT`, and Liquibase history-table statements. If output is large, write it to a controlled location using your CLI version's output mechanism and review with an appropriate tool. Never print secrets in SQL or logs.

`update-sql` is a **preview**, not a live update. Some logic relying on snapshots/metadata, preconditions, or state-dependent SQL can change between preview and execution. Differences in transactions, locks, privileges, or non-atomic DDL can still cause runtime failures. Even though it does not run application migrations, the preview command accesses the database and metadata, so use an appropriate account and environment.

### 5.4. Reconcile the Selected Set Against the Release Plan

Do not merely count changesets. Reconcile each changeset against release requirements:

| Question | How to Verify |
|---|---|
| Right root changelog and commit? | Compare release artifact, include paths, and changeset identities |
| All planned changes present? | Match change ID list against the release plan |
| Any out-of-scope changes? | Check context/label/dbms, SQL, and especially DML operations |
| Is the order correct? | Check changelog order, includes, and dependencies across tables |
| Any re-running changesets? | Check `runAlways`, `runOnChange`, and history |
| Any destructive DDL/DML? | Review `DROP`, type changes, broad `UPDATE`, column/table drops |
| Is rollback possible? | Inspect rollback definitions and test reversal on the matching DBMS |
| Right target and privileges? | Verify JDBC URL, database/schema, user, TLS, privileges, and history rows |

Only after this step decide whether to run `update` or adjust the changelog, filters, data, or deployment schedule.

## 6. Reconciling `DATABASECHANGELOG` and Checksums

Liquibase records changeset history in the `DATABASECHANGELOG` table in the database. Before updating, this table shows which changesets have already been recorded, along with their identity, timestamp, execution type, and checksum.

Illustrative query on a DBMS supporting this syntax:

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

Table/schema names can be customized away from defaults; some DBMSs require appropriate object qualification or quoting. Fields to understand:

- `ID` + `AUTHOR` + `FILENAME`: changeset identification components.
- `DATEEXECUTED` and `ORDEREXECUTED`: data showing recorded execution timestamp/order.
- `EXECTYPE`: execution status type, e.g., when a changeset was re-run.
- `MD5SUM`: checksum used to verify the recorded changeset definition.

### 6.1. Why Can an Already-Run Changeset Be Selected Again?

- `runAlways: true`: re-executed whenever an update evaluates the changeset and filters match.
- `runOnChange: true`: can re-run when its relevant definition changes per Liquibase's change-detection rules.
- A changeset never recorded in `DATABASECHANGELOG` of **the current target database** is treated as undeployed, even if it succeeded on another database.
- Changing `id`, `author`, or file path can make Liquibase treat it as a different changeset; never use this to "force" an out-of-band re-run.

### 6.2. A Checksum Mismatch Is Not an Invitation to Proceed

If an already-deployed changeset's content is modified outside Liquibase-permitted cases, Liquibase may raise a checksum mismatch error. This is a signal to investigate. Never arbitrarily delete history rows, edit checksums, change IDs, or enable `runAlways` to bypass the check.

A checksum is **not** a snapshot of the actual schema or data. A manually altered database can still have valid checksums. Therefore, alongside history, inspect objects, constraints, indexes, and data directly on the DBMS whenever risk is high.

### 6.3. About the History Lock

Liquibase uses `DATABASECHANGELOGLOCK` to coordinate changelog update sessions. Check lock status when planning parallel deployments or after an earlier deployment fails. This lock does not lock application queries and does not block manual out-of-band changes outside Liquibase. Never release a lock without verifying no migration process is still running.

## 7. Preconditions: The Boundary Between "Selected" and "Actually Changed"

A changeset can appear in the planned set yet skip executing its inner changes if a precondition fails. Example:

```yaml
- changeSet:
    id: 030-add-customer-email-index
    author: schema-team
    preConditions:
      - onFail: HALT
      - tableExists:
          tableName: customers
      - columnExists:
          tableName: customers
          columnName: email
    changes:
      - createIndex:
          tableName: customers
          indexName: idx_customers_email
          columns:
            - column:
                name: email
```

Suppose the changeset has not run and satisfies context/label/dbms. When `update` reaches it, Liquibase checks `customers` and the `email` column. If the check fails, `onFail: HALT` stops execution; the changeset does not become a successful migration.

Common policies:

| Handling Policy | General Consequence to Understand |
|---|---|
| `HALT` | Stops the update when the precondition fails |
| `WARN` | Warns and continues per Liquibase's mechanism |
| `CONTINUE` | Skips the changeset on that pass; may be reconsidered on a later run |
| `MARK_RAN` | Records the changeset as processed even though its inner changes did not run |

The validity of these values depends on precondition scope (changelog-level vs. changeset-level) and version; never assume every policy applies everywhere. For critical migrations, test behavior when preconditions fail.

Preconditions evaluate state at execution time; values can change after the preview step. Likewise, preconditions do not replace DBMS constraints, account privileges, or concurrency protections.

## 8. Cases Where Preview Differs from Actual Execution

### 8.1. History Changes Between Two Invocations

Pipeline A generates `update-sql` at 10:00. Pipeline B runs `update` at 10:01. When Pipeline A runs `update` at 10:02, the pending set may already have changed. Liquibase locks coordinate concurrent updates, yet do not freeze a preview into an immutable snapshot. Production workflows should restrict migration triggers and re-verify state close to deployment time.

### 8.2. Changelog or Parameters Change

A new commit, altered `includeAll` ordering, different context filter, or property substitution pointing to a different schema can all change the execution set and SQL. Never approve a preview SQL file if the release will run a different changelog or parameter set.

### 8.3. Database State and Data Change

Consider an `sqlCheck` precondition depending on row count. If data changes between preview and update, the check outcome can change. Similarly, an index created manually by a DBA before update can cause an index-creation changeset to fail even though it is not yet recorded in `DATABASECHANGELOG`.

### 8.4. Non-Atomicity of Certain Changes

Different DBMSs handle transactions around DDL differently. If a changeset contains multiple SQL statements that cannot execute atomically, a mid-flight failure can leave partial changes. Afterward, Liquibase history and actual schema must be reconciled before retrying. `update-sql` does not prove rollback capability for every statement.

### 8.5. Side Effects and External Data

An SQL preview cannot by itself prove that triggering notifications, calling external systems, firing DBMS triggers, or updating business data is safe. For large data changes, assess idempotency, transactions, deadlocks, lock duration, and recovery plans.

## 9. Combining `include`, `includeAll`, and Changeset Identification

A root changelog can include many files:

```yaml
databaseChangeLog:
  - include:
      file: db/changelog/001-schema.yaml
  - include:
      file: db/changelog/002-data.yaml
  - includeAll:
      path: db/changelog/releases
```

These files are illustrative paths only. When verifying the selected set, know:

1. Does CLI/Spring Boot point to the right root changelog?
2. Are all included files present in the current artifact?
3. Does include order align with data and schema dependencies?
4. Did `includeAll` accidentally pick up unapproved files?
5. Did file paths or `logicalFilePath` change in a way that alters changeset identity?

Liquibase identifies changesets by ID, author, and file path/identifier. Moving changelog files without accounting for identity can make Liquibase treat old changesets as new. With `includeAll`, never rely on incidental filesystem ordering; understand Liquibase's sorting rules and name files with explicit ordering when migrations depend on one another.

Even a valid context/label filter cannot fix the wrong root changelog. Therefore, checking the output list and `FILENAME` in history is essential before updating.

## 10. Spring Boot and CI/CD: Keeping Preview and Update Consistent

### 10.1. Spring Boot

When a Spring Boot application integrates Liquibase, settings such as `spring.liquibase.change-log`, contexts, and labels determine which changesets startup can select. Settings across profiles and environment variables may differ between local, staging, and production.

Key points to remember:

- Liquibase's connection may share the application DataSource or use a dedicated configuration, depending on Spring Boot settings.
- `change-log` selects the root changelog; Spring Boot's corresponding `contexts`/`label-filter` properties must be verified against your framework version.
- If multiple replicas start concurrently, each replica may invoke Liquibase. Liquibase locking coordinates runs, yet `runAlways` changesets may run sequentially multiple times.
- A successful application startup does not replace migration plan reports and history evidence in production.

If strict release governance is required, run Liquibase in a dedicated CI/CD job before deploying the application. That way the migration account holds dedicated DDL privileges while the application uses a more restricted account. The workflow must ensure the migration job's changelog and filters match what the application expects.

### 10.2. CI/CD: One Standardized Parameter Set Across All Steps

A pipeline should use standardized identical values for:

- URL, database/schema, driver, and migration identity.
- Root changelog and commit/artifact.
- Context filter, label filter, and changelog parameters.
- Liquibase version and related extensions.

Example deployment flow:

```mermaid
flowchart LR
    A["Version-locked changelog artifact"] --> B["Validate"]
    B --> C["Status --verbose"]
    C --> D["Update-sql and verify selected set"]
    D --> E{"Approved?"}
    E -- "No" --> F["Halt, adjust changelog/filters"]
    E -- "Yes" --> G["Update"]
    G --> H["Reconcile history and schema"]
```

Between preview and update, avoid mutating data/changelogs or running parallel migrations. For production, require approval of a non-sensitive manifest containing commit, environment, changeset list, artifact hash, and filters. Never place passwords or tokens in the manifest.

### 10.3. Planned Change Set Manifest

An example deployment-preparation record might contain the following information (this is illustrative documentation, not a mandatory Liquibase format):

```yaml
release: 2026-11-19-orders
changelog: db/changelog.yaml
database_environment: production
dbms: postgresql
context_filter: prod
label_filter: performance or operations
expected_changesets:
  - 004-add-prod-status-index
  - 005-refresh-deployment-marker
reviewed: true
```

This sample list assumes `001` and `002` were deployed earlier. In practice, manifests must be generated/reconciled from `status`, `update-sql`, and target database history. Never treat a `reviewed: true` field by itself as proof of approval or a digital signature; it is merely descriptive data.

## 11. Post-Update Verification

After `update` finishes, verify against the exact same database and filters:

1. Liquibase logs identify which changesets ran and the outcome of each.
2. `DATABASECHANGELOG` records the expected ID, author, filename, checksum, and timestamp.
3. Unselected changesets remain absent from history if they have never run.
4. The actual schema has the required tables, columns, indexes, and constraints.
5. Data changes have the expected row counts, conditions, and values.
6. The application is compatible with the new schema; critical tests pass.
7. If `runAlways` is used, observe re-runs at the expected frequency; do not infer run count solely from history row count.

A `status` check showing zero pending changesets is **not enough** to conclude a deployment succeeded operationally. `MARK_RAN` rows, out-of-band changes outside Liquibase, partial failures, or mismatches between expected and actual data all require additional verification.

If a migration fails, do not immediately delete `DATABASECHANGELOG` rows or release `DATABASECHANGELOGLOCK`. First verify transaction state, which SQL statements committed, whether the DBMS implicitly commits DDL, and whether a Liquibase process is still running. Recovery plans must match actual state, not merely prior preview outputs.

## 12. Diagnosing Common Changeset Selection Errors

| Symptom | Causes to Check | Resolution Path |
|---|---|---|
| `status` reports 0 pending despite expected changes | Wrong database, wrong root changelog, changeset already marked or filtered out | Check URL, schema, includes, history, and filters |
| Dev data appears in production | Non-mandatory context/label, CLI filter omitted, or misconfigured job | Check `@dev` expression, filter logic, DBMS permissions, and pipeline approvals |
| PostgreSQL changeset does not appear | `dbms` does not match connected DBMS | Verify DBMS type/version and matching SQL branch |
| `status` shows changes yet `update` halts | Preconditions, permissions, locks, checksums, or incompatible data | Inspect logs and database state at runtime |
| Preview and update select different sets | Another deployment occurred in between; changelog, filters, or data changed | Pin artifacts, avoid parallel runs, re-check state close to update |
| Changeset re-runs despite existing history | `runAlways` or `runOnChange` matched | Confirm this is intentional and repeating is safe |
| An old migration is treated as new | `id`, `author`, or `FILENAME` changed | Check paths, `logicalFilePath`, and history before continuing |
| Checksum mismatch | Edited an already-deployed changeset | Investigate difference, use a new changeset or proper formal workflow |
| Index creation has valid SQL yet fails | Index already exists, missing privileges, locks, or DBMS limits | Check actual schema, privileges, preconditions, and resources |
| Rollback preview targets wrong objects | Parameters, schema, or changelog differ from update run | Use exact snapshot config from deployment and inspect rollback SQL |

Diagnostics must pinpoint the **exact component causing the discrepancy**: connection config, filter expression, Liquibase history, changelog definition, preconditions, or DBMS. Avoid blindly tweaking multiple settings at once before identifying the root cause.

## 13. Self-Check Hands-On Exercise

Suppose the changelog from section 4 is used against a PostgreSQL database that has already successfully deployed `001` and `002`, but has not run `003`, `004`, or `005`.

**Scenario A:** Run `update` with context `dev` and label filter `sample-data`. By definition, which changesets are selected to run?

- `001` and `002` already have history and are skipped by default.
- `003` is selected because context `@dev` and label `sample-data` match.
- `004` and `005` are excluded because they require context `@prod`.

**Scenario B:** On a PostgreSQL database already containing `001`, `002`, `004`, `005`, run `update` again with context `prod` and label filter `performance or operations`.

- `001`, `002`, and `004` are normally skipped because they already ran.
- `003` is excluded because context `@dev` does not match.
- `005` executes again due to `runAlways: true`, provided preconditions and runtime conditions allow.

**Scenario C:** On a fresh database, run context `prod` with label filter set solely to `performance`.

- `001` and `002` have no label restrictions and remain in the evaluated set.
- `004` matches context, label, and PostgreSQL and is selected.
- `005` has label `operations`, which does not match the filter, so it is not selected.
- `003` requires `@dev` and is not selected.

**Discussion questions:**

1. Why is a passing `validate` insufficient to prove the changeset set is right?
2. Why is an SQL preview generated on staging not proof that production will run identically?
3. Does omitting the context filter guarantee that changesets tagged with context `dev` are excluded?
4. When IDs or file paths change, how is changeset identity affected?
5. Why must both `DATABASECHANGELOG` and the actual schema be reconciled after execution?
6. If a selected changeset has a `MARK_RAN` precondition, what can happen to history and data?

This exercise provides scenarios solely for prediction and verification. No migration commands are executed against a database within the scope of this document.

## 14. Operational Rules Before Clicking Update

To check the changeset set consistently before `update`, teams should follow these rules:

- Confirm **the right database, right changelog, right commit, right Liquibase version, and right filters**.
- Distinguish loaded changesets, pending changesets scheduled for processing, and actually executed changesets.
- Run `validate` to check the changelog; run `status --verbose` to view undeployed items; run `update-sql` to review SQL.
- Never assume contexts/labels are an absolute safety mechanism; understand behavior when filters are omitted as well.
- Inspect `dbms`, `includeAll`, paths, `logicalFilePath`, and `runAlways`/`runOnChange` flags.
- Reconcile the changeset list against `DATABASECHANGELOG` history, preconditions, data dependencies, and rollback plans.
- Never edit deployed changesets, delete history, or clear checksums to mask errors without investigating.
- In CI/CD, lock artifacts and parameter sets between preview and update; minimize parallel deployments.
- Archive the reviewed list and SQL without secrets, then verify results again after `update`.
- If output looks abnormal, stop before altering the database and determine whether the cause lies in configuration or data.

**Conclusion:** Checking the selected changeset set before updating bridges changelog design and controlled migration operations. Context, label, and DBMS filters define scope; `DATABASECHANGELOG` and checksums reflect history; preconditions govern runtime behavior; and `status` and `update-sql` provide observable evidence before deployment. Only when inputs and preview outputs match the release plan does the team have a sound basis to execute `update` and verify outcomes afterward.
