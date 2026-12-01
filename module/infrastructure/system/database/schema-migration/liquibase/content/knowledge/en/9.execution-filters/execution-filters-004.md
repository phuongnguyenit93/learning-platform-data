# Context and Label Filter Expressions in Liquibase

## 1. The Role of Filters in a Migration Run

The `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module focuses on managing schema and data changes with **changelogs, changesets, preconditions, checksums, and deployment history**; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In that model, **contexts** and **labels** allow controlling *which changesets are selected for execution consideration* during a Liquibase `update` or related operation.

For example, a single changelog may contain shared schema changes, sample data for development, test data for QA, and changes targeted at a specific release. You do not need four copies of the same changelog: you can attach metadata to changesets and pass filters at runtime. However, a miswritten condition or a run that forgets a filter can select more changesets than intended. Understanding **Boolean expressions**, declaration placement, and how Liquibase behaves when **no filter is passed** is essential before introducing this practice to production.

Both filter types combine changelog metadata with runtime parameters, yet their modes of expression differ:

| Criterion | Contexts | Labels |
|---|---|---|
| Common purpose | Select environment/execution context: `development`, `qa`, `production`, `seed` | Mark change groups: `release-2026-11`, `compliance`, `hotfix`, `seed` |
| Declared on changeset | `contextFilter` in modern versions; older versions may use `context` | `labels` |
| Selected on CLI run | `--context-filter` in supported versions; older versions may use `--contexts` | `--label-filter` |
| Expressions | Can declare `AND`, `OR`, `NOT`, `()` conditions in the changeset's context filter | Typically attach a list of labels to the changeset and write the label selection expression at **runtime** |
| When no runtime filter is passed | Changesets with ordinary contexts can still run; contexts requiring explicit selection use the `@` prefix | Changesets with labels can still run if no label filter is passed |

**Principle:** contexts and labels are configuration-based changeset selection conditions, **not an authorization mechanism**, and they do not replace preconditions. They do not verify whether a database is staging or production, do not inspect actual data, and do not guarantee that rollback is possible.

## 2. Changeset Selection Model: From Metadata to Outcome

A changeset can carry multiple conditions: context, labels, DBMS scope, preconditions, execution history state, and checksum. The selection and execution process can be visualized as follows:

```mermaid
flowchart TD
    A[Read changelog and changeset] --> B{Matches context filter?}
    B -- No --> X[Skip on this run]
    B -- Yes --> C{Matches label filter?}
    C -- No --> X
    C -- Yes --> D{Other conditions and history allow?}
    D -- No --> Y[Do not execute or handle per applicable rule]
    D -- Yes --> E[Check preconditions and execute change]
    E --> F[Record per DATABASECHANGELOG mechanism]
```

This diagram explains the logical relationship and does not model every internal branch of Liquibase. In practice, Liquibase also evaluates `dbms`, `runAlways`, `runOnChange`, preconditions, and `DATABASECHANGELOG` history according to each command's rules. A changeset must satisfy **all** active filters together to have a chance to execute; being selected by context does not mean it bypasses the label filter or preconditions.

The most common pitfall: **attaching a context or label to a changeset does not automatically force the runner to specify a filter**. Behavior when a filter is omitted must be designed deliberately, especially for test data or sensitive operations.

## 3. Boolean Expression Syntax

Liquibase supports expression operators for filtering contexts and labels in their respective roles:

| Symbol | Meaning | Example | Interpretation |
|---|---|---|---|
| `AND` or `and` | All conditions satisfied together | `qa AND smoke` | Both `qa` and `smoke` present |
| `OR` or `or` | At least one condition true | `qa OR staging` | Either `qa` or `staging` present |
| `!` | Negation | `!production` | `production` is absent from the evaluated set |
| `(...)` | Grouping conditions | `qa AND (smoke OR regression)` | Has `qa` and one of the other two tags |
| `,` | Usually expresses an OR choice | `qa,staging` | Selects `qa` or `staging` |

**Operator precedence:** negation (`!`) is typically evaluated before `AND`, followed by `OR`. To make documentation easy to review and reduce reliance on guesswork, **use parentheses** when mixing operators. Writing `qa AND (smoke OR regression)` is clearer than `qa AND smoke OR regression`.

Example:

```text
qa AND (smoke OR regression)
```

| Evaluated Value Set | Does Expression Evaluate True? | Reason |
|---|---|---|
| `qa,smoke` | Yes | Has `qa` and `smoke` |
| `qa,regression` | Yes | Has `qa` and `regression` |
| `qa` | No | Missing both `smoke` and `regression` |
| `smoke,regression` | No | Missing `qa` |
| `production,smoke` | No | Does not have `qa` |

The table above describes **Boolean logic when an expression is evaluated against a set of values**; it does not mean the same expression is written in the same place for both contexts and labels. For contexts, expressions typically live on the changeset; for labels, the label selection expression typically lives in `--label-filter` at runtime. This distinction is key in the following sections.

## 4. Context Expressions: Declaring Conditions on Changesets

### 4.1. `contextFilter` Can Contain Expressions

YAML changelog example:

```yaml
databaseChangeLog:
  - changeSet:
      id: seed-customer-qa
      author: database-team
      contextFilter: "qa or staging"
      changes:
        - insert:
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 1001
              - column:
                  name: full_name
                  value: "Quality Assurance Customer"
      rollback:
        - delete:
            tableName: customer
            where: "id = 1001"
```

The changeset is marked `qa or staging`. When run with context `qa`, it matches; when run with `staging`, it also matches; with context `production`, it does not match. `rollback` is declared to illustrate reversing sample data. On a real database, ensure sample IDs do not collide with business data and that deleting rows does not destroy data created afterward.

Another context expression example:

```yaml
contextFilter: "development and !expensive"
```

This expression matches when runtime specifies `development` and does not include `expensive`. If an expensive migration needs to run separately, operators can use a dedicated workflow and context group. However, `!expensive` is not a safeguard when no context filter is supplied; see section 4.3.

### 4.2. Passing Context Filters on the CLI

Common invocations with CLI versions supporting `--context-filter`:

```bash
liquibase --defaults-file=config/liquibase-qa.properties --context-filter=qa status --verbose
liquibase --defaults-file=config/liquibase-qa.properties --context-filter=qa update-sql
liquibase --defaults-file=config/liquibase-qa.properties --context-filter=qa update
```

The runtime parameter `qa` supplies the context to match against expressions attached to changesets. Multiple contexts can be passed, such as `--context-filter=qa,staging`, to supply multiple values in syntax supported by your version. When expressing a tighter relationship like `qa AND smoke`, understand the difference between the **context set supplied by the runner** and the **condition expression placed on the changeset**. Never assume every location interprets expressions identically without verifying in your active version.

The changeset attribute name can be `context` in older changelogs and `contextFilter` in newer ones; depending on version, the CLI flag can be `--contexts` or `--context-filter`. When reusing docs or commands from legacy projects, check `liquibase --help` and the changelog syntax of your actual version.

### 4.3. When No Runtime Context Is Passed: Risk of Running More Broadly Than Expected

Suppose a changeset has:

```yaml
contextFilter: "development"
```

If you run `liquibase update` **without providing a context filter**, Liquibase typically **does not use context to exclude that changeset**; an ordinary-context changeset can still run. This is dangerous when an author assumes tagging `development` is enough to keep sample data out of production.

For changesets permitted to run only when the operator **actively** selects a context, Liquibase supports the `@` prefix in context expressions, for example:

```yaml
contextFilter: "@development"
```

With `@development`, the changeset requires the context to be explicitly specified in the run command and satisfy the condition; if no runtime context is passed, that changeset will not be selected simply due to a missing filter. The `@` prefix is especially helpful for seed data, experimental operations, or changes that should only be triggered inside a controlled workflow.

Basic behavior comparison:

| Changeset Metadata | Runtime with no context filter | Runtime `development` | Runtime `production` |
|---|---|---|---|
| No context | Eligible for selection | Eligible for selection | Eligible for selection |
| `contextFilter: "development"` | Eligible for selection | Matches | Does not match |
| `contextFilter: "@development"` | Does not match | Matches | Does not match |
| `contextFilter: "qa or staging"` | Eligible for selection | Does not match | Does not match |

"Eligible for selection" in the table refers only to the **context condition**; changesets remain subject to labels, DBMS, preconditions, and history state. `@` reduces the risk of forgetting a context, yet does not prove the environment is actually development. If someone runs `--context-filter=development` while pointing the URL at production, Liquibase will not catch that mistake on its own.

## 5. Label Expressions: Tagging Changesets, Boolean Filtering at Runtime

### 5.1. `labels` Is Classification Metadata

YAML example:

```yaml
databaseChangeLog:
  - changeSet:
      id: create-audit-index
      author: database-team
      labels: "release-2026-11,compliance"
      changes:
        - createIndex:
            indexName: idx_audit_event_created_at
            tableName: audit_event
            columns:
              - column:
                  name: created_at
      rollback:
        - dropIndex:
            indexName: idx_audit_event_created_at
            tableName: audit_event
```

The changeset carries two labels: `release-2026-11` and `compliance`. Labels group changes by release, work type, owner, or business policy. **Do not use labels to alter migration order**: if the `audit_event` table has not yet been created, a matching label will not make `createIndex` succeed.

Avoid treating the `labels` string on a changeset as the default place to write logical operations like `compliance AND hotfix` to specify when a change is picked. The common, easily governed pattern is to declare **one or more labels** on the changeset and then use a **Boolean expression at runtime** to select among those labels.

### 5.2. Filtering with `--label-filter`

The following commands illustrate runner-side operations:

```bash
# Select changesets with the compliance label
liquibase --defaults-file=config/liquibase-prod.properties --label-filter=compliance status --verbose

# Select changesets carrying both labels
liquibase --defaults-file=config/liquibase-prod.properties --label-filter="release-2026-11 AND compliance" update-sql

# Select either group while excluding experimental
liquibase --defaults-file=config/liquibase-prod.properties --label-filter="(release-2026-11 OR hotfix) AND !experimental" update-sql
```

For example, `release-2026-11 AND compliance` matches changesets carrying both labels. `release-2026-11 OR hotfix` matches if at least one label is present. `!experimental` excludes changesets carrying the `experimental` label within the expression scope. When combining multiple operators, use parentheses so reviewers understand the condition at a glance.

In shells, parentheses, spaces, `!`, `&`, and special characters may be interpreted by the shell before reaching Liquibase. Enclose expressions in quotes appropriate for PowerShell, Bash, or your CI runner and verify the actual command; the examples above use double quotes suitable for most simple cases, though escaping rules can vary in specific scripts.

### 5.3. No `--label-filter` Does Not Mean Labeled Changesets Will Not Run

If a changeset has `labels: "compliance"` and the runner passes no label filter, that changeset **can still be selected**. Labels do not act as a lock requiring a label to be specified on every run. Conversely, when a label filter is passed, changesets **without labels** are typically treated as shared changesets and selected if other conditions allow.

| Labels on Changeset | No `--label-filter` | Filter `compliance` | Filter `release AND compliance` |
|---|---|---|---|
| No labels | Eligible for selection | Eligible for selection | Eligible for selection |
| `compliance` | Eligible for selection | Matches | Does not match |
| `release,compliance` | Eligible for selection | Matches | Matches |
| `release,experimental` | Eligible for selection | Does not match | Does not match |

This matters in CI/CD: a job passing only `--label-filter=compliance` still runs **unlabeled** changesets such as shared schema migrations. If a job's requirement is "run only one special change and no other changesets," a label filter alone cannot guarantee that; design a separate changelog/job or appropriate command selection and inspect all pending changesets.

## 6. Combining Contexts and Labels: Two Filter Gates Simultaneously

When a changeset declares both `contextFilter` and `labels`, both conditions participate in the decision. Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: qa-smoke-seed
      author: database-team
      contextFilter: "@qa"
      labels: "seed,smoke"
      changes:
        - insert:
            tableName: test_fixture
            columns:
              - column:
                  name: fixture_id
                  valueNumeric: 100
              - column:
                  name: fixture_name
                  value: "quick-smoke"
      rollback:
        - delete:
            tableName: test_fixture
            where: "fixture_id = 100"
```

This changeset is a test-data change assuming the `test_fixture` table already exists. `@qa` requires the runner to supply the matching context; `seed,smoke` allows filtering by purpose. Look at the outcome table across **both filters**:

| Command run: context | Command run: label | Matches this changeset? | Explanation |
|---|---|---|---|
| Not passed | Not passed | No | `@qa` requires an explicit context |
| `qa` | Not passed | Yes | Context matches; without a label filter, labels do not exclude the changeset |
| `qa` | `smoke` | Yes | Both conditions match |
| `qa` | `seed AND smoke` | Yes | Changeset carries both labels |
| `qa` | `compliance` | No | Label filter does not match |
| `production` | `smoke` | No | Context does not match |

CLI example to **preview** SQL in QA:

```bash
liquibase --defaults-file=config/liquibase-qa.properties \
  --context-filter=qa \
  --label-filter="seed AND smoke" \
  update-sql
```

The trailing `\` in the example is Bash line continuation. If running in PowerShell, use a single-line command or PowerShell's line continuation syntax; do not copy `\` expecting every terminal to interpret it identically.

The relationship to remember is **matching context AND matching label AND other matching conditions**. Never assume `qa OR smoke` across the two filter systems means it runs when only one system matches; they are two separate evaluation gates.

## 7. Self-Contained Changelog Example with Shared Changes and Per-Environment Data

The changelog below illustrates shared schema changes and two seed data groups that can be actively triggered. Assume the DBMS supports the used change types:

```yaml
databaseChangeLog:
  # 1. Shared schema: no context/label so every environment receives it
  - changeSet:
      id: create-app-setting
      author: database-team
      changes:
        - createTable:
            tableName: app_setting
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: setting_key
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
              - column:
                  name: setting_value
                  type: VARCHAR(255)
      rollback:
        - dropTable:
            tableName: app_setting

  # 2. Sample data for development environment
  - changeSet:
      id: seed-app-setting-development
      author: database-team
      contextFilter: "@development"
      labels: "seed,nonprod"
      changes:
        - insert:
            tableName: app_setting
            columns:
              - column:
                  name: id
                  valueNumeric: 101
              - column:
                  name: setting_key
                  value: "demo_mode"
              - column:
                  name: setting_value
                  value: "enabled"
      rollback:
        - delete:
            tableName: app_setting
            where: "id = 101"

  # 3. Data for smoke tests on QA
  - changeSet:
      id: seed-app-setting-qa
      author: database-team
      contextFilter: "@qa"
      labels: "seed,smoke"
      changes:
        - insert:
            tableName: app_setting
            columns:
              - column:
                  name: id
                  valueNumeric: 201
              - column:
                  name: setting_key
                  value: "smoke_mode"
              - column:
                  name: setting_value
                  value: "enabled"
      rollback:
        - delete:
            tableName: app_setting
            where: "id = 201"
```

In this example, the shared table-creation changeset has no filters and can run before seed data. Both seed changesets use `@` to restrict running when contexts are omitted. The IDs are assumed unique in test data; if modifying or deleting data with foreign keys, rollback must be redesigned accordingly.

**Expected table on a clean database:**

| Runner Configuration | Changesets Expected to Be Selected by Context + Label |
|---|---|
| Neither context nor label filter passed | `create-app-setting` |
| Context `development`, no label filter passed | `create-app-setting`, `seed-app-setting-development` |
| Context `qa`, label `smoke` | `create-app-setting`, `seed-app-setting-qa` |
| Context `qa`, label `nonprod` | Only `create-app-setting` |
| Context `production`, label `seed` | Only `create-app-setting` |
| Context `development,qa`, label `seed` | `create-app-setting` and both seed changesets |

This table assumes all three changesets have **never run**, there are no other preconditions, and the database permits executing the SQL. In a database with existing history, changesets already recorded in `DATABASECHANGELOG` normally do not re-run without configurations like `runAlways`/`runOnChange`. Filters do not replace history checks.

## 8. Organizing Expressions by Environment and Deployment Purpose

One convention that reduces confusion is separating classification axes cleanly:

| Axis | Reference Values | Used In |
|---|---|---|
| Environment | `development`, `qa`, `staging`, `production` | Contexts |
| Work type | `seed`, `schema`, `backfill`, `hotfix` | Labels |
| Release wave | `release-2026-11`, `release-2026-12` | Labels |
| Special review | `compliance`, `manual-review`, `experimental` | Labels |

These are team conventions, not mandatory Liquibase keywords. You can use contexts for features or labels for environments if there is a clear rationale, but a project should maintain a stable rule so expressions do not become confusing.

**Recommendation for core schema changes:** generally do not attach a context that excludes a mandatory migration from production solely by environment. If every environment needs a table/column, let that changeset apply consistently. Conversely, sample data or experimental steps can use `@development` or `@qa`. Labels such as `release`/`hotfix` primarily support grouping and approval workflows; when filtering by release label, check whether unlabeled shared changesets will still execute.

### 8.1. In CI/CD: Record Full Filters for Every Job

Example commands a QA job might run:

```bash
liquibase --defaults-file=config/liquibase-qa.properties --context-filter=qa --label-filter=smoke validate
liquibase --defaults-file=config/liquibase-qa.properties --context-filter=qa --label-filter=smoke status --verbose
liquibase --defaults-file=config/liquibase-qa.properties --context-filter=qa --label-filter=smoke update-sql
```

After reviewing the planned SQL, the `update` step uses the **exact same database, changelog artifact, context filter, and label filter** that were checked. Changing a filter between `update-sql` and `update` can produce a completely different set of executed changesets. Jobs should log non-secret filter values, Liquibase version, and changelog artifact, while independently verifying the target URL/database.

Never treat `--context-filter=production` as protection against hitting the wrong database: if the URL points to QA, Liquibase can still execute production-context changesets on QA. Credential governance, environment verification, pipeline protections, and approval requirements must be built separately.

### 8.2. In Spring Boot: Mapping to Application Properties

When Liquibase runs at application startup via Spring Boot, configuration typically uses the `spring.liquibase` prefix:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    contexts: "qa"
    label-filter: "smoke"
```

This example only illustrates properties supported by Spring Boot in compatible versions. Check your active Spring Boot version: some versions or integrations use different label/context property names, and Spring Boot's runtime syntax does not necessarily mirror CLI flags verbatim. If migrations are run both by a pipeline CLI job and by the application at startup, ensure both mechanisms use the exact same changelog, metadata schema, and expected filters.

Especially with multiple replicas, instances may race to run migrations and are coordinated by `DATABASECHANGELOGLOCK` when sharing the lock table. Locking only serializes runs; it **does not fix misconfigured contexts/labels**. One replica configured with `qa` and another with `production` connecting to the same database can still select two different changeset sets depending on which runs first.

## 9. Combining Filters with `dbms`, Preconditions, and Deployment History

### 9.1. `dbms` Is Not a Context or Label

`dbms` restricts a changeset by database management system type. For instance, a changeset using PostgreSQL syntax can declare `dbms: postgresql`. This adds a compatibility condition, not an environment tag. If a changeset specifies `dbms: postgresql`, `contextFilter: "@qa"`, `labels: "smoke"`, it only has a chance to run when the DBMS matches **and** the other filters are satisfied.

### 9.2. Preconditions Check State; Filters Select Scope

Preconditions such as `tableExists`, `columnExists`, or `sqlCheck` inspect database state at execution time. Contexts and labels do not verify whether a table exists or data has been backfilled. For example, a changeset selected with label `compliance` still needs proper conditions if its SQL assumes a table created in an earlier step.

Do not use `onFail: MARK_RAN` to silently mark a mandatory schema change as executed when a filter skipped its prerequisite. That can produce a history that looks complete while the actual schema lacks objects. For mandatory migrations, typically `HALT` and fix the configuration or changelog order.

### 9.3. Filters Do Not Re-Run Already Recorded Changesets

Once a changeset has executed, Liquibase tracks its identity (`id`, `author`, file identity) and checksum in `DATABASECHANGELOG`. Changing filters on a later deployment does not make an already-run changeset execute again. Conversely, a changeset that **has not run** because it did not match a filter can become pending on a later run when the runner changes filters.

Changing `contextFilter` or `labels` on an already-deployed changeset is also a change whose impact on history and checksums must be checked against your Liquibase version. Never edit identifiers, `logicalFilePath`, or delete history just to force a changeset to re-run. When new schema changes are needed, prefer adding a clear new changeset and managing its deploy/rollback lifecycle separately.

## 10. Verifying Expressions with Specific Scenarios

Before adopting in CI/CD, verify at least these cases on a test database:

1. **No filter passed:** identify which changesets still run when the runner forgets both context and label filters; verify the effect of `@`.
2. **One context passed:** compare `qa`, `production`, and `development` against the same changelog; ensure test seeds cannot leak into production.
3. **Multiple contexts passed:** test `AND`, `OR`, `!`, and `()` expressions if used by the project; review the full truth table.
4. **One or more labels passed:** test `--label-filter=seed`, `--label-filter="release AND compliance"`, and negated labels; check whether unlabeled changesets are selected.
5. **Combining contexts and labels:** confirm both filters take effect without assuming OR between the two axes.
6. **Fresh database and database with history:** a filtered-out changeset is not the same as an executed changeset; confirm via `status --verbose` and `DATABASECHANGELOG`.
7. **SQL review:** run `update-sql` with the exact filter that will be used for `update`, comparing changeset counts and order in the log.
8. **Rollback:** verify a rollback plan appropriate for the changesets that actually ran; never assume flipping a filter rolls back a migration.

Example checks without executing DDL/DML on a test environment:

```bash
liquibase --defaults-file=config/liquibase-test.properties --context-filter=qa --label-filter="seed AND smoke" validate
liquibase --defaults-file=config/liquibase-test.properties --context-filter=qa --label-filter="seed AND smoke" status --verbose
liquibase --defaults-file=config/liquibase-test.properties --context-filter=qa --label-filter="seed AND smoke" update-sql
```

`validate` verifies many structural changelog rules but does not prove filter logic meets business requirements. `status` and `update-sql` reveal pending changesets and planned SQL under current settings, yet you must still test execution on a representative database to catch data, permission, transaction, or DBMS capability errors. Before production, compare outputs against a reviewed decision table.

## 11. Common Errors and Diagnostics

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| `development` seed data appears in production | `update` ran without a context filter; metadata only listed `development` without `@` | Check command logs, URL, `DATABASECHANGELOG` history; use `@` when explicit context selection is required |
| Ran `smoke` filter yet shared schema still updated | Schema changeset has no labels and remained eligible | Review changelog design; understand that label filters do not automatically exclude unlabeled changesets |
| `qa` changeset did not run | Changeset has `@qa` and runner passed no context; or actual context differs | Confirm `--context-filter`, Spring Boot config, and executed records |
| `qa AND smoke` gives unexpected results | Expression placed in the wrong spot (contexts on changeset vs labels at runtime), missing parentheses, or missing value | Separate both axes, write a truth table, and check each condition |
| Command works locally but fails in CI | Different defaults path, shell quoting, flag name, or Liquibase version | Inspect final rendered command, CLI version, working directory, and effective parameters |
| Executed changeset does not re-run even after filter changes | `DATABASECHANGELOG` recorded the changeset as executed | Check history; create a new changeset for new changes rather than editing metadata to force execution |
| Prod specifies the right context yet hits the wrong database | Context does not verify the connection environment | Reconcile JDBC URL, credentials, database/schema, and pipeline privilege locks |
| Two runners execute different migration sets | Mismatched filters, artifacts, or schema metadata | Compare configurations and `DATABASECHANGELOGLOCK`; standardize pipeline before rollout |

During investigation, log non-secret parameters (changelog, context filter, label filter, Liquibase version) and never print passwords/tokens. Never manually edit `DATABASECHANGELOG` to make filters appear "right" in an environment; fix the configuration or add a verified corrective changeset.

## 12. Liquibase Filter Design Checklist

- [ ] Consistent convention established: contexts express execution scope; labels express change groups or releases.
- [ ] Mandatory schema changesets apply consistently across every environment that needs them, without unintended filter exclusion.
- [ ] Seed data and opt-in operations use `@context` where appropriate.
- [ ] The team knows that **omitting context/label filters** can select more changesets than expected.
- [ ] Boolean expressions use `AND`, `OR`, `!`, parentheses, and clear lists; truth tables exist for complex expressions.
- [ ] Label expressions are supplied at runtime when filtering attached labels; `labels` metadata is not confused with `--label-filter`.
- [ ] Context and label filters are treated as two combined conditions, not an inferred OR between them.
- [ ] Database URL, schema, and access privileges are checked independently; filters are not treated as a security mechanism.
- [ ] CLI, Spring Boot, and CI/CD share the naming convention and use the exact options of the running version.
- [ ] `validate`, `status --verbose`, `update-sql`, and `update` use the exact same reviewed changelog, context, label, and database configuration.
- [ ] Tested scenarios with no filter, single filter, multiple filters, sample data, and production-like setups.
- [ ] Rollbacks, preconditions, `DATABASECHANGELOG` history, and `DATABASECHANGELOGLOCK` are evaluated alongside changeset selection conditions.

Context and label filter expressions allow a single Liquibase changelog to serve multiple scenarios, provided you clearly understand **who attaches metadata, who supplies filters, where expressions are evaluated, and what happens when filters are omitted**. Use context expressions to describe contextual conditions on changesets, use label expressions at runtime to select label groups, and verify the changeset set using planned SQL and database history before deploying. This is a vital part of a verified migration workflow in `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`.
