# Changesets Not Running Due to Filters, History, or Identity

## 1. Understanding the Symptom Before Fixing

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners master managing schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A common operational issue is that a changeset exists in the changelog, yet **update** does not execute it, or **status** does not list it as pending as expected.

Symptoms can appear in several forms:

- The changeset does not appear in `status` output.
- `update` finishes successfully, yet no SQL is executed.
- The changeset runs locally, but not in staging or production.
- A new changeset is added to a file, yet Liquibase does not pick it up.
- The changelog is included, yet a specific changeset is skipped.
- A changeset already ran in one environment, yet is treated as pending in another.
- Liquibase reports a checksum mismatch or that the changeset already ran, even though a developer just edited the file.
- `update-sql` does not display the statements the team expected.

Do not start by deleting the history table, changing IDs, or running `changelog-sync`. First classify the cause. A changeset not running typically falls into one of these categories:

1. **Filters:** context, label, DBMS, or environment configuration prevents the changeset from being selected.
2. **History:** Liquibase has already recorded the changeset as executed in `DATABASECHANGELOG`.
3. **Identity:** the ID, author, or changelog path Liquibase reads does not match the stored identity.
4. **Changelog structure:** the file is not included, included with the wrong path/order, or the resource is not packaged.
5. **Preconditions:** conditions halt, skip, or mark the changeset as ran.
6. **Checksums and rerun modes:** content changed, yet the changeset is not configured to rerun, or stops due to checksum validation.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish changesets excluded by filters from changesets already recorded in history.
- Properly understand the roles of ID, author, filename, and `logicalFilePath`.
- Inspect effective contexts, labels, DBMS, preconditions, and properties.
- Use `status`, `history`, `validate`, `update-sql`, and history queries to identify root causes.
- Understand the impact of checksums, `runOnChange`, `runAlways`, and history synchronization commands.
- Fix the true cause without skewing deployment history across environments.

**Principle:** "Did not run" is an observation, not a diagnosis. Determine whether Liquibase loaded the changeset, whether it selected the changeset, and whether history already considers it executed.

## 2. How Liquibase Decides Whether to Execute a Changeset

You can visualize the flow at a high level:

```mermaid
flowchart TD
    A["Load root changelog"] --> B["Load include / includeAll"]
    B --> C["Build changeset identity"]
    C --> D{"Already in DATABASECHANGELOG?"}
    D -- "Yes" --> E["Not pending under normal execution"]
    D -- "No" --> F{"Selected by context / label / DBMS?"}
    F -- "No" --> G["Skipped in this run"]
    F -- "Yes" --> H{"Preconditions pass?"}
    H -- "No" --> I["HALT / CONTINUE / MARK_RAN / WARN"]
    H -- "Yes" --> J["Execute changeset"]
    J --> K["Record appropriate history"]
```

This is a diagnostic model, not a description of every internal detail across all Liquibase versions. The key point is that a changeset is only considered for execution if it belongs to the loaded changelog, is properly identified, is not already considered executed in history, and passes selection and execution checks.

### 2.1. The First Three Questions

When a changeset does not run, ask in order:

1. **Can Liquibase see the changeset?** Check root changelog, includes, paths, and the artifact.
2. **Does Liquibase consider the changeset pending?** Check `DATABASECHANGELOG`, `status`, and identity.
3. **If pending, is it selected and does it pass preconditions?** Check context, label, DBMS, preconditions, and runtime config.

This classification prevents altering history when the real issue is simply a misconfigured context filter.

## 3. Context Filters: Changesets Can Be Excluded from a Run

Contexts group changesets by purpose or environment, such as sample data, testing, demos, or conditional deployment sets.

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 101-load-demo-data
      author: platform
      context: demo
      changes:
        - insert:
            schemaName: app
            tableName: regions
            columns:
              - column:
                  name: code
                  value: DEMO
              - column:
                  name: name
                  value: Demo region
```

The changeset above is tagged with context `demo`. When running via CLI, filters are passed through the context parameter supported by your Liquibase version:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --context-filter=demo \
  update
```

In older versions, the parameter name may be `--contexts`; in newer versions, `--context-filter` is the documented syntax. Check `liquibase update --help` on the exact binary in your pipeline. In Spring Boot, the property is typically `spring.liquibase.contexts`.

### 3.1. Omitting Filters and Default Behavior

Contexts have default behavior that often surprises teams: when no context filter is supplied, Liquibase generally allows changesets with contexts to run; once a filter is supplied, changesets must match that filter. Therefore, merely adding `context: demo` should not be treated as a security barrier ensuring the changeset can never run in production.

If operators must specify a context explicitly, Liquibase supports declaring a required context using the `@` prefix in the changeset's context in supported versions:

```yaml
- changeSet:
    id: 102-load-demo-only
    author: platform
    context: "@demo"
    changes:
      - sql:
          sql: INSERT INTO app.regions(code, name) VALUES ('DEMO', 'Demo region');
```

Context filter semantics and syntax can vary by version; verify against the documentation/CLI help of your deployed version. Even when using required contexts, do not treat them as database authorization. Production still needs privileges, approvals, and pipeline guardrails.

### 3.2. Filters Can Exclude Changesets Without Raising an Error

Suppose the pipeline passes:

```bash
liquibase --context-filter=production update
```

while the changeset declares `context: demo`. Liquibase excludes the changeset per the filter. The `update` command can still finish normally because no matching changesets need execution.

To diagnose:

- Inspect the `context` value in the changeset itself.
- Inspect the actual CLI arguments passed by the job.
- Inspect `spring.liquibase.contexts` if running via Spring Boot.
- Check environment variables, command-line overrides, and external config files outside the JAR.
- Run `status --verbose` with the exact same target and filters.
- Run `update-sql` with the exact same filters to see which SQL is selected.

Do not inspect using a `status` command without filters and infer behavior for a production `update` running with different filters.

### 3.3. Multiple Contexts and Expressions

A changeset can specify multiple contexts; filters can use logical expressions per version syntax. When using multiple values, verify exact OR/AND, negation, and grouping semantics. Simple example:

```yaml
- changeSet:
    id: 103-seed-reference-data
    author: platform
    context: dev,test
    changes:
      - sql:
          sql: INSERT INTO app.reference_codes(code) VALUES ('SAMPLE');
```

This example illustrates assigning multiple contexts, not a substitute for verifying complex expression syntax. Avoid writing long filter expressions without testing them per environment.

## 4. Label Filters: Classifying Releases or Change Groups

Labels work similarly to contexts in selecting a subset of changesets, but are typically used to group by release, feature, or deployment wave.

Example:

```yaml
- changeSet:
    id: 201-add-reporting-index
    author: analytics
    labels: reporting,release-2026-11
    changes:
      - createIndex:
          schemaName: app
          tableName: orders
          indexName: idx_orders_created_at
          columns:
            - column:
                name: created_at
```

Run with a label filter:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --label-filter=release-2026-11 \
  update
```

In Spring Boot, the corresponding property is typically `spring.liquibase.label-filter`.

### 4.1. Contexts and Labels Are Not Interchangeable

| Criterion | Context | Label |
|---|---|---|
| Typical purpose | Group by environment or runtime context | Group by release/feature/scope |
| Changeset attribute | `context` | `labels` |
| Current CLI | `--context-filter` (version-dependent) | `--label-filter` |
| Spring Boot | `spring.liquibase.contexts` | `spring.liquibase.label-filter` |
| Diagnostics | Inspect assigned `context` and actual filter | Inspect `labels` and actual filter expression |

Do not use `context` for every purpose just because "environment" sounds convenient. Pick a consistent convention and document which filters the pipeline passes.

### 4.2. A Wrong Label Filter Can Make Changesets Vanish from the Plan

For instance, a changeset has label `release-2026-11`, yet the job passes `--label-filter=release-2026-10`. The changeset does not match the filter and will not be selected.

Check:

- Do labels match the naming convention in spelling and letter case?
- Does the running changelog file match the version containing the label?
- Is the pipeline passing a filter from a stale environment variable?
- Do parentheses or logical operators alter the expression's meaning?
- Are `status` and `update-sql` executed with the exact same filters?

A run producing no SQL does not prove the changeset was already applied.

## 5. DBMS Filters: Changesets Intended for a Different Database

The `dbms` attribute restricts a changeset to the specified database type. For example, a change using PostgreSQL syntax:

```yaml
- changeSet:
    id: 301-create-postgres-extension
    author: platform
    dbms: postgresql
    changes:
      - sql:
          sql: CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

If the current database is MySQL, this changeset does not match the DBMS and will not execute as a PostgreSQL changeset.

### 5.1. Verify Which DBMS Liquibase Detects

Do not infer the DBMS solely from hostnames or environment names. Check:

- The actual JDBC URL.
- The JDBC driver and database product name.
- `--url`/datasource configuration.
- Spring Boot configuration and active profiles.
- Any database proxy or compatibility layer if present.
- The DBMS value recognized by Liquibase in logs/diagnostics for your version.

A wrong JDBC URL can cause the DBMS filter to exclude changesets or cause the command to fail before reaching that step.

### 5.2. DBMS Filters Do Not Auto-Translate SQL

`dbms: postgresql` does not convert PostgreSQL SQL into portable SQL. When supporting multiple DBMSs, create separate DBMS-specific changesets or use portable change types where appropriate. Setting `dbms` explicitly avoids running incompatible syntax, yet each platform still requires testing.

### 5.3. Distinguishing DBMS Filters from Preconditions

- `dbms` selects changesets based on the database engine type.
- `preConditions` checks database state prior to executing the changeset.

For example, `dbms: postgresql` only says the changeset targets PostgreSQL; it does not confirm an extension is installed, privileges are granted, or prerequisite tables exist. Those assumptions require preconditions or separate checks.

## 6. Preconditions Can Cause a Changeset to Be Skipped

Preconditions evaluate conditions before running a changeset. A failing precondition can halt the update, skip the changeset, or mark it as ran depending on configuration.

Example:

```yaml
- changeSet:
    id: 401-add-customer-status
    author: customer-team
    preConditions:
      - onFail: HALT
      - not:
          - columnExists:
              schemaName: app
              tableName: customers
              columnName: status
    changes:
      - addColumn:
          schemaName: app
          tableName: customers
          columns:
            - column:
                name: status
                type: varchar(24)
```

This changeset only adds the column if it does not exist yet. If the column already exists, the precondition fails and `onFail: HALT` stops the update.

### 6.1. Common onFail Behaviors

| Value | General Behavior | Consequence to Understand |
|---|---|---|
| `HALT` | Stops update when precondition fails | Requires investigation and fixing the condition/state |
| `CONTINUE` | Skips the changeset in the current run | Changeset can be re-evaluated in a future update |
| `MARK_RAN` | Skips payload yet records changeset as ran | Subsequent runs generally will not execute it |
| `WARN` | Logs a warning and proceeds per defined behavior | Warnings must not be treated as proof the condition passed |

`onError` handles errors while evaluating the precondition; it differs from `onFail`, which handles a condition evaluating to false. Verify exact syntax and behavior for your Liquibase version.

### 6.2. MARK_RAN Can Create the Illusion That a Changeset Ran

If a precondition uses `onFail: MARK_RAN`, Liquibase can record the changeset in `DATABASECHANGELOG` even though its change payload did not execute. Thereafter, `status` no longer lists that changeset as pending under that recorded identity.

Example:

```yaml
- changeSet:
    id: 402-add-status-if-missing
    author: customer-team
    preConditions:
      - onFail: MARK_RAN
      - not:
          - columnExists:
              schemaName: app
              tableName: customers
              columnName: status
    changes:
      - addColumn:
          schemaName: app
          tableName: customers
          columns:
            - column:
                name: status
                type: varchar(24)
```

If the column already exists, the changeset may be marked as ran. That is only valid when the existing object has been verified to match the desired definition. If the column exists with the wrong type, nullability, or default, `MARK_RAN` can mask schema drift.

Do not use `MARK_RAN` as a generic way to bypass errors. Inspect the actual schema and history before accepting this state.

### 6.3. Preconditions Do Not Replace External Dependency Checks

SQL preconditions can verify tables/columns/data, yet generally cannot prove:

- No older application version is still running.
- No worker or report still reads the column.
- An external job has completed.
- A backup restored cleanly.
- Operational approval has been granted.

Those checks require quality gates and evidence from the deployment platform.

## 7. DATABASECHANGELOG History: The Changeset May Have Already Run

Liquibase records processed changesets in the `DATABASECHANGELOG` table. A changeset is identified by an identity tuple primarily consisting of:

- `ID`
- `AUTHOR`
- `FILENAME`

`FILENAME` is the logical path Liquibase uses for the changelog; when `logicalFilePath` is set, this logical value can differ from the physical path in the repository.

If Liquibase finds a matching identity record in history, the changeset is generally no longer pending and `update` will not run it again as a new changeset.

### 7.1. Querying History

Example query on a database with default history table/column names:

```sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

The table may reside in another schema or use a custom configured name. Identify the exact schema/catalog and DBMS case-sensitivity rules. Never query a different database and draw conclusions about the target.

### 7.2. Compare Full Identity Rather Than Looking Only at ID

Suppose a file contains:

```yaml
- changeSet:
    id: 501-add-index
    author: platform
    changes:
      - createIndex:
          tableName: orders
          indexName: idx_orders_status
          columns:
            - column:
                name: status
```

If history already contains `ID=501-add-index` with a different `AUTHOR` or `FILENAME`, Liquibase does not necessarily treat it as the same changeset. Conversely, seeing the same ID is not enough to claim a changeset hasn't run if author and filename also match.

Compare all three components and verify the logical file path.

### 7.3. EXECTYPE Explains How a Changeset Was Recorded

The `EXECTYPE` column records the execution type logged by Liquibase. Depending on scenario and version, you may see values such as `EXECUTED`, `RERAN`, or `MARK_RAN`.

- `EXECUTED`: the changeset was executed.
- `RERAN`: the changeset was re-executed via an applicable mechanism, such as `runOnChange`/`runAlways`.
- `MARK_RAN`: the changeset was marked as ran without executing its payload in the normal way.

Do not look solely at `EXECTYPE`; inspect `DATEEXECUTED`, `ORDEREXECUTED`, checksums, and actual schema state.

## 8. Identity Changes When Moving or Renaming Changelogs

A common cause is renaming or moving a changelog file to another directory after changesets have already run.

Original example:

```text
db/changelog/releases/001-orders.yaml
```

Later the file is moved to:

```text
db/changelog/orders/001-orders.yaml
```

If the logical filename identity changes, Liquibase can treat changesets in the moved file as different identities and consider them pending, even though ID and author are unchanged.

### 8.1. Using logicalFilePath to Stabilize Identity

`logicalFilePath` lets you declare the logical path used for changeset identity, which is helpful when moving physical files while preserving historical identity.

Illustrative example:

```yaml
databaseChangeLog:
  - logicalFilePath: db/changelog/releases/001-orders.yaml
  - changeSet:
      id: 601-add-order-source
      author: orders-team
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: source
                  type: varchar(32)
```

Exact syntax and scope of `logicalFilePath` depend on changelog format and Liquibase version. When moving deployed files, check the documentation for your running version and compare stored `FILENAME` values before editing.

### 8.2. Do Not Add logicalFilePath Arbitrarily

Changing `logicalFilePath` after multiple environments have already deployed can create identity divergence across databases. Determine which `FILENAME` values are recorded in `DATABASECHANGELOG`, then select a strategy compatible across all environments.

Do not bulk-edit history with ad-hoc SQL. Changing identity is a metadata migration with long-term consequences.

## 9. Changelog Not Included or Included Incorrectly

A changeset cannot run if the file containing it is not part of the root changelog actually loaded by Liquibase.

Root changelog example:

```yaml
databaseChangeLog:
  - include:
      file: releases/001-schema.yaml
  - include:
      file: releases/002-orders.yaml
```

If an author creates `releases/003-reporting.yaml` without including it, changesets in the new file will not appear in the plan.

### 9.1. Checking Include Paths

Common causes:

- New file was not included.
- Relative path is resolved from a different location than assumed.
- CLI and Spring Boot load different root changelogs.
- Resource is missing from the deployed classpath/JAR.
- Filename casing differs on Linux.
- `includeAll` points to the wrong directory or ignores files due to naming rules.
- Build artifact does not yet contain the new changelog file.
- A profile or property overrides `spring.liquibase.change-log`.

### 9.2. includeAll and File Ordering

`includeAll` automatically loads files in a directory per Liquibase's sorting rules. Therefore:

- Use filenames with deterministic ordering.
- Keep draft files or non-changelog files out of scanned directories.
- Verify recursive/include behavior per version.
- Do not rely on OS filesystem ordering if the pipeline requires a specific order.
- Inspect `update-sql` output to confirm the changesets actually load.

A file existing in the repository does not mean it is present in the artifact or root changelog.

## 10. Checksum Mismatch Is Not the Same as a Pending Changeset

Liquibase stores a checksum for each changeset in `DATABASECHANGELOG`. When an already-executed changeset is modified, Liquibase detects the checksum difference and stops with a validation error.

This differs from a changeset skipped by filters:

- **Already ran, checksum mismatch:** history recognizes the changeset, but current content differs from what was recorded.
- **Not yet run, excluded by filter:** changeset is not in history and is not selected in this run.
- **Not yet run, different identity:** Liquibase may treat it as a brand new changeset.
- **Already `MARK_RAN`:** history records the changeset even though the payload did not execute normally.

### 10.1. Why Should Deployed Changesets Not Be Edited?

Suppose the following changeset ran in staging:

```yaml
- changeSet:
    id: 701-normalize-customer-code
    author: customer-team
    changes:
      - sql:
          sql: >
            UPDATE app.customers
            SET customer_code = upper(customer_code)
```

Later, the author edits the SQL to add `WHERE customer_code IS NOT NULL`. Although the change looks small, the checksum changes. Production, which has not run it yet, would execute the new SQL while staging ran the old SQL.

Standard practice is to leave deployed changesets intact and add a new changeset for fixes or compensating updates. If history must be adjusted for an exceptional situation, prepare an approved plan and test across all environments.

### 10.2. runOnChange

`runOnChange: true` allows a changeset to rerun whenever its checksum changes according to Liquibase rules. This is typically suitable for replaceable view definitions or stored logic when the workflow is designed around definition updates.

```yaml
- changeSet:
    id: 702-refresh-customer-view
    author: customer-team
    runOnChange: true
    changes:
      - createView:
          schemaName: app
          viewName: v_customer_summary
          replaceIfExists: true
          selectQuery: SELECT customer_id, customer_name FROM app.customers
```

Do not use `runOnChange` as a general way to patch already-executed DML migrations. Any content change can cause the changeset to rerun and mutate data again.

### 10.3. runAlways

`runAlways: true` causes a changeset to execute on every applicable update, even when its content has not changed, per Liquibase version behavior.

Use it only when the operation genuinely must repeat and is safe under repeated execution. For example, a control-state update can be designed to be idempotent; an `INSERT` without a unique key or an additive DML statement can cause duplicate side effects.

Both `runOnChange` and `runAlways` remain subject to the root changelog, filters, and runtime configuration. They do not force a changeset excluded by DBMS/context/label filters to execute.

## 11. Distinguishing Filters, Preconditions, and History with Tools

No single command explains every cause. Combine commands using the exact same configuration.

### 11.1. validate

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  validate
```

`validate` detects certain changelog structural issues, file reference problems, or invalid definitions supported by your version. It does not prove changesets will be selected by filters, does not prove runtime SQL is valid, and does not prove data satisfies preconditions.

### 11.2. status --verbose

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="jdbc:postgresql://db-host:5432/orders" \
  --username=migration_user \
  --context-filter=production \
  --label-filter=release-2026-11 \
  status --verbose
```

Use the exact same URL, changelog, contexts, labels, schema, and properties as the real `update` command. `status --verbose` reveals which changesets remain pending under the current configuration; if a changeset does not appear, inspect filters, history, and changelog loading next.

### 11.3. history

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="jdbc:postgresql://db-host:5432/orders" \
  --username=migration_user \
  history
```

`history` shows changesets already deployed according to Liquibase history. Cross-check against `DATABASECHANGELOG` when you need ID, author, filename, timestamp, and execution type.

### 11.4. update-sql

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="jdbc:postgresql://db-host:5432/orders" \
  --username=migration_user \
  --context-filter=production \
  --label-filter=release-2026-11 \
  update-sql
```

`update-sql` previews the expected SQL for the selected changeset set without executing SQL. If expected SQL does not appear, compare filters, history, and root changelog before running `update`.

### 11.5. update

Only run `update` after confirming the right target, selected changesets, and expected SQL. `update` executes changes; it is not a non-destructive diagnostic command.

Commands and parameters can differ across Liquibase versions. Check `liquibase <command> --help` on the exact binary used in the environment, especially when local CLI differs from CI.

## 12. Diagnosing Spring Boot Properties

When Liquibase runs via Spring Boot, filters and changelogs usually come from application YAML/properties, profiles, environment variables, or command-line arguments.

Example:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    contexts: production
    label-filter: release-2026-11
    default-schema: app
```

Key properties:

| Property | Role |
|---|---|
| `spring.liquibase.enabled` | Enables/disables Liquibase auto-configuration |
| `spring.liquibase.change-log` | Root changelog |
| `spring.liquibase.contexts` | Context passed to Liquibase |
| `spring.liquibase.label-filter` | Label filter |
| `spring.liquibase.default-schema` | Default schema |
| `spring.liquibase.liquibase-schema` | Schema holding Liquibase management tables if configured |
| `spring.liquibase.database-change-log-table` | Custom history table name if configured |
| `spring.liquibase.database-change-log-lock-table` | Custom lock table name if configured |

Verify property names and capabilities for your Spring Boot version. Do not assume the CLI and Spring Boot use the same filters simply because they read the same changelog file.

### 12.1. Property Precedence

Values in `application.yml` can be overridden by:

- `application-<profile>.yml`.
- Environment variables.
- Java system properties.
- Command-line arguments.
- `SPRING_APPLICATION_JSON`.
- Config server or external files outside the JAR.
- Test properties or dynamic properties.

When it runs locally but fails in production, gather the active profiles and effective values of context/label/changelog/URL. If using Actuator `env` or `configprops`, secure the endpoints and redact sensitive data.

### 12.2. Environment Variable Examples

```bash
SPRING_LIQUIBASE_CONTEXTS=production
SPRING_LIQUIBASE_LABEL_FILTER=release-2026-11
SPRING_LIQUIBASE_CHANGE_LOG=classpath:db/changelog/db.changelog-master.yaml
```

Variable names map to properties via Spring Boot's relaxed binding rules. Verify actual variable names and effective values rather than inspecting only sample manifests.

## 13. Decision Table: Symptoms and Causes

| Symptom | Possible Cause | First Step to Check |
|---|---|---|
| Changeset missing from `status` | Already ran or excluded by filter | Compare history, filters, and identity |
| `update` succeeds with no SQL | No matching pending changesets | `status --verbose` and `update-sql` with same filters |
| Runs locally, not in production | Different profile/filter/URL/artifact | Compare runtime config and root changelog |
| New changeset does not appear | Not included or file missing from artifact | Check root changelog and resource path |
| Same ID yet treated as pending | Different author/filename/logical path | Compare full ID, AUTHOR, FILENAME |
| Reports checksum mismatch | Already-executed changeset content edited | Compare history and source control |
| Precondition halts update | Condition failed or query error | Read `onFail`/`onError` and check data |
| Does not run on current DBMS | `dbms` mismatch | Verify JDBC URL/product name |
| Marked ran with no SQL | `MARK_RAN` or history sync operation | Inspect `EXECTYPE` and preconditions |
| `runOnChange` does not rerun | Checksum unchanged or filtered out | Check checksum and filters |
| `runAlways` does not run | Not loaded/selected or failed earlier | Check root changelog/filters/logs |
| `status` and `update` differ | Different URL, changelog, filters, or version | Compare all arguments/runtime |
| CLI runs, Spring Boot does not | Two processes using different configs | Compare properties, profiles, and datasource |

## 14. Step-by-Step Diagnostic Workflow

### Step 1: Pin Down the Exact Target

Record database host/service, database name, schema, user, Liquibase version, root changelog, and run timestamp. Never extrapolate local results to production.

### Step 2: Confirm the Changeset Is in the Root Changelog

Check `include`, `includeAll`, paths, classpath, and deployed artifact. Verify the new file actually exists inside the migration package/container.

### Step 3: Compare Identity

Record `id`, `author`, file path, and `logicalFilePath` if present. Match all three identity components against `DATABASECHANGELOG` rows.

### Step 4: Inspect History

Use `history` and query `DATABASECHANGELOG`. Inspect `EXECTYPE`, `DATEEXECUTED`, `ORDEREXECUTED`, `MD5SUM`. Determine whether the changeset ran, was marked ran, or has no record.

### Step 5: Inspect Filters

Compare context, label, DBMS, and actual pipeline/Spring Boot arguments. Run `status --verbose` and `update-sql` with the exact same filters.

### Step 6: Inspect Preconditions

Read `preConditions`, `onFail`, `onError`, and check the queries/objects used by preconditions. Determine whether the changeset hit `HALT`, `CONTINUE`, or `MARK_RAN`.

### Step 7: Inspect Checksums and Rerun Modes

If history already contains the changeset, check whether current source was edited. Check `runOnChange`, `runAlways`, and checksums. Do not delete history to force a rerun.

### Step 8: Choose the Right Fix

- Wrong filter: fix filter configuration or metadata per policy.
- Missing include: add the file to the root changelog and test.
- Unintended identity change: restore stable identity following a reviewed process.
- Changeset already ran but logic must change: create a new changeset.
- Precondition failed: fix data/object state or condition after verifying business requirements.
- Incorrect `MARK_RAN`: follow an approved history repair workflow and reconcile schema.

### Step 9: Verify After Fixing

Run `validate`, `status --verbose`, and `update-sql` with the right configuration. Only after confirming expected SQL and target, run `update`. Then inspect `DATABASECHANGELOG`, schema, data, and application behavior.

## 15. History Commands You Should Not Use to "Force Execution"

### 15.1. changelog-sync

`changelog-sync` marks selected changesets as ran without executing their payload as `update` does. It is useful when a database was created manually or baselined via a verified process, yet can also cause unexecuted changesets to be skipped permanently later.

Do not use `changelog-sync` to address a changeset missing from `status`. If the cause is a context filter, it can mark the wrong set of changesets. If the schema lacks the objects, history will no longer reflect reality.

### 15.2. clear-checksums

`clear-checksums` clears stored checksums per Liquibase's mechanism so checksums are recalculated on the next appropriate update. It does not remove changeset identity, does not turn already-ran changesets back into pending ones, and does not force SQL to rerun.

Do not use this command to fix filters, include paths, or filename identity. Use it only when a checksum issue has been analyzed and has an approved remediation plan.

### 15.3. validCheckSum

`validCheckSum` allows Liquibase to accept a specific checksum in controlled scenarios. It is not a blanket workaround to mask edits to deployed changesets. Document the reason, version scope, and evidence that the new content does not create inconsistencies across environment histories.

### 15.4. Do Not Edit DATABASECHANGELOG via Manual SQL

Deleting rows or editing ID/author/filename/checksum directly can make Liquibase rerun DDL/DML or skip unapplied changes. If history repair is required, prepare a reviewed plan, take backups, verify actual schema/data state, and test on a clone first.

## 16. Practical Example: Seed Changeset Does Not Run in Staging

**Context:** A changeset loading region codes has `context: reference-data`. It runs locally, yet staging lacks the new data.

```yaml
- changeSet:
    id: 801-load-region-codes
    author: platform
    context: reference-data
    changes:
      - loadData:
          schemaName: app
          tableName: region_codes
          file: data/region-codes.csv
          relativeToChangelogFile: true
          separator: ","
```

The staging pipeline runs:

```bash
liquibase \
  --context-filter=production \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update
```

### 16.1. Diagnosis

- The changeset has `context: reference-data`.
- The pipeline selects only context `production`.
- Assuming no other filters and the root changelog includes the file, the changeset is excluded from this run.
- `update` finishes without executing that changeset.

Verify next with `status --verbose` and `update-sql` using the exact same filter. If the changeset is absent from `DATABASECHANGELOG`, this indicates the filter is likely the cause; still verify the root changelog and identity.

### 16.2. How to Fix

If reference data must be loaded in staging and production, the team can:

- Adjust the context according to an approved convention.
- Pass all required contexts in the pipeline filter.
- Separate shared seed data from environment-specific contexts if it truly belongs everywhere.
- Add pipeline tests proving the changeset is selected.

Do not use `changelog-sync` to mark the changeset as ran, since that will not load the data.

### 16.3. Verification

1. Run `status --verbose` with the updated filter.
2. Confirm the changeset appears in the pending list.
3. Run `update-sql` and inspect the expected insert/load statements.
4. Run `update` against the exact staging database.
5. Inspect `DATABASECHANGELOG`.
6. Reconcile row counts and key values in `region_codes`.
7. Re-run `status` to confirm the changeset is no longer pending.

## 17. Practical Example: Changeset Appears Pending After File Rename

**Context:** Changeset `901-add-order-source` already ran in production inside `db/changelog/legacy/orders.yaml`. A PR moves the file to `db/changelog/orders/orders.yaml`, keeping the same ID and author. After deployment, Liquibase treats the changeset as pending.

### 17.1. Diagnosis

In `DATABASECHANGELOG`, the old record has:

```text
ID       = 901-add-order-source
AUTHOR   = orders-team
FILENAME = db/changelog/legacy/orders.yaml
```

The new changelog uses a different logical filename. Because identity includes the file path, the same ID/author with a different filename is treated as a different changeset.

### 17.2. How to Handle

- Do not run `update` before understanding why the changeset is treated as new.
- Check whether `logicalFilePath` changed.
- If the goal is purely a physical move, determine how to preserve a stable logical path using syntax compatible with your version.
- Check whether all environments share the same filename history.
- Test against a database copy with representative history.
- Deploy only after `status`, `history`, and schema all yield expected results.

Do not delete the old record or add duplicate IDs to force Liquibase to match.

## 18. Checklist to Prevent Changesets from Being Skipped

### Changelog and Identity

- [ ] Root changelog matches what the process actually runs.
- [ ] New files are included or placed in the right `includeAll` directory.
- [ ] Resources are present in the artifact/classpath.
- [ ] IDs and authors are stable with no unintended duplicates.
- [ ] Logical filename is stable; moving deployed files is planned carefully.
- [ ] `logicalFilePath` is used consistently if needed.

### Filters and Preconditions

- [ ] Changeset context matches runtime filters.
- [ ] Labels and label filter expressions are correct.
- [ ] DBMS filter matches the actual database.
- [ ] Pipeline and Spring Boot pass the same filter policy.
- [ ] Precondition `onFail`/`onError` behaviors are clearly understood.
- [ ] `MARK_RAN` is only used when object state has been verified.
- [ ] Contexts/labels are not relied upon as authorization controls.

### History and Checksums

- [ ] `DATABASECHANGELOG` inspected on the exact target.
- [ ] Full ID, AUTHOR, and FILENAME compared.
- [ ] `EXECTYPE`, `DATEEXECUTED`, and checksums inspected when needed.
- [ ] Deployed changesets are not arbitrarily modified.
- [ ] `runOnChange`/`runAlways` are intentional and safe for repeated execution.
- [ ] History is not deleted/edited and `clear-checksums` is not used to bypass diagnostics.

### Verification

- [ ] `validate` passes.
- [ ] `status --verbose` uses the exact same filters as `update`.
- [ ] `update-sql` outputs the expected SQL.
- [ ] `update` runs against the right URL/schema and artifact.
- [ ] History, schema, data, and application are verified post-run.

## 19. Self-Check Questions

1. Which three components form the changeset identity Liquibase uses to match history?
2. Why can a context filter allow `update` to finish successfully while skipping a changeset?
3. How do contexts and labels differ in intended usage?
4. How does `dbms` differ from a precondition?
5. How does `MARK_RAN` affect `DATABASECHANGELOG` and subsequent runs?
6. Why can renaming a changelog file make an already-executed changeset appear pending?
7. Which scenario does `logicalFilePath` help resolve?
8. How does a checksum mismatch differ from a pending changeset?
9. What effects do `runOnChange` and `runAlways` have?
10. Why does `clear-checksums` not force an already-executed changeset to rerun?
11. What risk does `changelog-sync` introduce if the schema has not yet been applied?
12. Why must `status` and `update-sql` be run with the exact same filters as `update`?
13. If the CLI runs a changeset yet Spring Boot does not, which configurations should be compared?
14. When should you create a new changeset instead of editing an old one?

## 20. Key Principles to Remember

- Classify the cause as filter, history, identity, include, precondition, or checksum before fixing.
- Context, label, and DBMS filters can exclude changesets from a run; inspect the actual filters of the target environment.
- Precondition `CONTINUE` skips in the current run; `MARK_RAN` records the changeset even though its payload did not run.
- Liquibase matches history by ID, author, and logical filename—not by ID alone.
- Moving or renaming deployed changelogs requires evaluating `logicalFilePath`.
- `DATABASECHANGELOG` records execution history; it does not prove current schema and data are valid.
- Checksum mismatch usually means deployed content was altered; create a new changeset for new behavior.
- `runOnChange` and `runAlways` must be designed for safe repeated execution.
- `validate` does not replace `status`, `update-sql`, DBMS testing, and post-migration data checks.
- `changelog-sync` marks changesets as ran without executing payloads; never use it to force changesets to run.
- `clear-checksums` does not make already-ran changesets pending.
- Always use the same URL, changelog, filters, schema, and version when comparing `status`, `update-sql`, and `update`.

**Conclusion:** When a changeset does not run, determine whether Liquibase loaded the file, whether its identity matches history, whether filters selected it, and how preconditions evaluated it. `DATABASECHANGELOG`, `status`, `history`, `validate`, and `update-sql` provide complementary lenses to locate the cause. Fix filters, includes, or identity appropriately; if deployed migration logic must change, add a new changeset. This approach keeps history consistent and ensures every environment deploys the exact same traceable changes.
