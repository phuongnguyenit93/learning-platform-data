# Contexts and Grouping Execution Purposes in Liquibase

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learn how to manage schema and data changes with Liquibase using **changelogs, changesets, preconditions, checksums, and deployment history**, while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When a single changelog is shared across multiple environments and deployment workflows, the next question is: *which changesets should run in this deployment?* **Contexts** are one of the mechanisms that help answer that question.

Contexts are especially useful for sample data, test fixtures, operations serving only a specific run mode, or an explicitly selected deployment purpose. They must be designed carefully: an ordinary context **does not by default prevent a changeset from running when no filter is passed**, and contexts do not replace database state checks, permission management, or production approval workflows.

## 1. What Is a Context and What Problem Does It Solve?

A **context** is a tag attached to a changeset so Liquibase can decide whether the changeset is eligible for execution in a given run. The operator or CI/CD system selects the set of contexts for the run; Liquibase evaluates that set against the **context expression** on the changeset.

For example, a team has three categories of changes:

1. **Mandatory schema**: creating tables, adding columns, and creating keys so the application works in every environment.
2. **Development/testing support data**: creating mock users, sample orders, fixtures, or integration test data.
3. **Intentional operations**: loading demo data for a presentation or running a separately approved maintenance step.

One changelog can contain all three categories, but not every run needs demo data or fixtures. With contexts, the team maintains a single reviewable migration sequence while selecting optional changesets to apply in each run.

```text
Changelog managed in Git
        |
        +-- 001: Create product table (mandatory)
        |
        +-- 002: Load demo data        [@demo-data]
        |
        +-- 003: Create test fixtures  [@test-fixtures]
        |
        +-- 004: Add mandatory column (no context)
        |
        v
Liquibase command + selected context
        |
        v
Filter unexecuted changesets -> check conditions -> execute -> record history
```

A context is a changeset selection condition, not a separate database, a separate transaction, or a security boundary. For a changeset already recorded as executed in `DATABASECHANGELOG`, changing the context on a subsequent run does not make it re-run automatically unless specialized configuration or attributes alter execution behavior.

## 2. Distinguishing `contextFilter`, Runtime Context, and Version-Specific Naming

The two sides of the filter serve different roles:

| Location | Example | Meaning |
|---|---|---|
| In the changeset | `contextFilter: "@demo-data"` | Specifies the context condition for the changeset to be eligible to run |
| On the Liquibase CLI | `--context-filter=demo-data` | Selects the context for the CLI run |
| In Spring Boot | `spring.liquibase.contexts: demo-data` | Configures the context passed by the application to Liquibase |

In modern Liquibase versions, the changeset attribute is typically written as `contextFilter`, and the CLI option is typically `--context-filter`. Many older examples or versions use `context` in the changelog or `--contexts` on the CLI. When working on a real project, check the documentation for the **exact Liquibase version being run**; do not copy option names from another version's documentation and assume they are always equivalent aliases.

Minimal structural example:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-product"
      author: "database-team"
      changes:
        - createTable:
            tableName: product
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: sku
                  type: VARCHAR(64)
                  constraints:
                    nullable: false
                    unique: true

  - changeSet:
      id: "002-seed-demo-product"
      author: "database-team"
      contextFilter: "@demo-data"
      changes:
        - insert:
            tableName: product
            columns:
              - column:
                  name: id
                  valueNumeric: 900001
              - column:
                  name: sku
                  value: "DEMO-001"
      rollback:
        - delete:
            tableName: product
            where: "sku = 'DEMO-001'"
```

Changeset `001` has no context because creating the table is mandatory. Changeset `002` has `@demo-data`: this is an **explicit context selection required** style, appropriate for data intended only for demos. The value `@demo-data` should be enclosed in quotes in YAML; do not leave `@` as the leading character of an unquoted scalar.

## 3. The Most Important Rule: Omitting a Filter Does Not Mean Running Only Common Changes

A very common misconception is how Liquibase behaves when **no context filter is passed at runtime**.

- A changeset **without a context declared** can run in every update if not yet executed.
- A changeset with an ordinary context declared, such as `contextFilter: "dev"`, **can still run when the update passes no context filter**.
- A changeset declaring a context prefixed with `@`, such as `contextFilter: "@demo-data"`, requires that context to be explicitly selected to be eligible to run.

The table below illustrates this for changesets **not yet recorded as executed**, ignoring other conditions such as `dbms`, preconditions, and SQL errors:

| `contextFilter` on changeset | No filter passed at runtime | Run with `demo-data` | Run with `prod` |
|---|---|---|---|
| Not declared | Runs | Runs | Runs |
| `"dev"` | Runs | Skipped | Skipped |
| `"prod"` | Runs | Skipped | Runs |
| `"@demo-data"` | Skipped | Runs | Skipped |
| `"@test-fixtures"` | Skipped | Skipped | Skipped |

**Practical consequence:** attaching `contextFilter: "dev"` to a changeset containing test data is not enough to guarantee it will not run in production. If a production job forgets to pass a filter, Liquibase can still select that changeset. For optional data that must be explicitly enabled, use `@` and inspect the update plan before execution.

The `@` prefix is neither an access permission nor an authentication mechanism. If production configuration accidentally passes `demo-data`, the corresponding changeset can still run. Therefore, combine environment configuration, change reviews, least-privilege permissions, and actual state checks rather than treating contexts as an absolute safety barrier.

## 4. Context Expressions: OR, AND, NOT, and Parentheses

Liquibase supports context expressions so a single changeset can satisfy multiple scenarios. In YAML changelogs, write expressions as quoted strings to avoid YAML-significant characters:

```yaml
contextFilter: "dev OR test"
```

Example expressions:

| Expression | Intent |
|---|---|
| `"dev"` | Intended for runs with context `dev`; for runs without a filter, remember the rule in section 3 |
| `"dev OR test"` | Allowed when `dev` or `test` is selected |
| `"dev AND seed"` | Eligible only when both `dev` and `seed` are selected |
| `"dev AND !prod"` | Requires `dev` and that `prod` is not selected |
| `"(dev OR test) AND seed"` | Explicitly groups conditions to avoid operator precedence confusion |
| `"@seed-data"` | Requires `seed-data` to be explicitly selected |

Liquibase supports comma-separated syntax in some context expressions, commonly used with OR semantics. For readability and to reduce confusion, write `OR`, `AND`, `!`, and parentheses explicitly when complex conditions are needed. Context names should be short, free of accents/diacritics, and consistent between changelogs and deployment configurations.

**Distinguish the two sides:** writing `contextFilter: "dev OR test"` in a changeset is a requirement on the changelog side; passing `--context-filter=dev,test` on the CLI selects contexts on the runtime side. Do not assume that combining expressions and context sets will always behave as expected when multiple operators are involved; create a test database and use change-listing/SQL preview commands to verify.

### 4.1. Example Requiring Two Conditions Together

Suppose loading sample data is allowed in the dev environment only when the pipeline actively enables `seed`:

```yaml
databaseChangeLog:
  - changeSet:
      id: "010-load-dev-sample"
      author: "database-team"
      contextFilter: "dev AND seed"
      changes:
        - insert:
            tableName: product
            columns:
              - column:
                  name: id
                  valueNumeric: 900002
              - column:
                  name: sku
                  value: "DEV-SAMPLE"
      rollback:
        - delete:
            tableName: product
            where: "sku = 'DEV-SAMPLE'"
```

This example illustrates the AND operator, yet remember that **if no context filter is supplied at runtime, an expression without `@` can still be accepted by Liquibase**. For tasks that must only be explicitly enabled, design a simple opt-in context such as `"@dev-seed"` and pass `dev-seed` only from a controlled job. Do not rely on complex expressions as a production-blocking mechanism.

### 4.2. Verify Negation Logic

An expression like `"!prod"` is easily misunderstood if one assumes that an environment passing no context is equivalent to `prod`. No filter provided does not necessarily mean the team is deploying to a safe environment to run every non-production change.

For demo data or destructive maintenance, **avoid using `!prod` negation as the sole safeguard**. Use a clear opt-in context, combined with environment-type checks and CI/CD approvals. For mandatory checks tied to database state, use an appropriate precondition.

## 5. Grouping by Execution Purpose Instead of Only by Environment Name

Labeling a changeset simply as `dev` or `prod` may seem convenient, but a single deployment can have multiple independent purposes. For example, dev needs both fixtures and demos; staging sometimes needs anonymized demo data; production needs mandatory schema changes but must not load fixtures.

Design contexts around **independently selectable purposes**:

| Purpose Group | Suggested Context Name | Usage |
|---|---|---|
| Mandatory schema changes | No context set | Every environment receives the same required schema set |
| Test data for integration tests | `@test-fixtures` | Enabled only in test jobs authorized to load fixtures |
| Feature demonstration data | `@demo-data` | Enabled only when a demo is needed |
| Seed data for local development | `@local-seed` | Enabled only in controlled development configurations |
| Optional maintenance tasks | `@maintenance` | Enabled by maintenance jobs with separate approval; review SQL carefully |

A schema update required by the application should not be locked inside `@prod` just because it is currently being deployed to production. Doing so can cause dev and test to miss required changes; schemas begin to drift, and bugs surface only at release time. Keep core changes without a context unless there is a specific design reason and the release flow has been verified.

A context name like `prod` also does not prove the JDBC connection points to production. Liquibase uses the name passed by the operator, so choosing a context and choosing a database are two separate decisions. The target database must be confirmed via URL/schema/credentials, and execution permissions must be appropriate.

### 5.1. Example Master Changelog with Clear Groups

You can organize files as follows:

```text
db/changelog/
├── master.yaml
└── changes/
    ├── 001-create-product.yaml
    ├── 002-add-product-price.yaml
    ├── 003-seed-demo-product.yaml
    └── 004-seed-test-fixtures.yaml
```

The master changelog declares a fixed order:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-product.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-product-price.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-seed-demo-product.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/004-seed-test-fixtures.yaml
      relativeToChangelogFile: true
```

In `003-seed-demo-product.yaml`, attach `contextFilter: "@demo-data"` to the corresponding changeset. In `004-seed-test-fixtures.yaml`, attach `contextFilter: "@test-fixtures"`. The first two files contain only mandatory changesets and need no context. A production run that selects no context will apply pending core changes and skip changesets requiring `@`.

The advantage of this layout is that reviewers clearly see the order and purpose of each file. However, **directory or file names do not automatically filter execution**: `include` only tells Liquibase to read the files. The decision to execute rests with each changeset and the runtime conditions of the deployment.

## 6. Combining Contexts with `include`, `includeAll`, and Other Filters

In versions that support configuring contexts on `include` or `includeAll`, you can scope a group of included changelogs—for example, to mark multiple changesets as belonging to the same group. When combining include-level and changeset-level contexts, Liquibase may combine the conditions. Verify the exact combination rules and scope of effect in the reference documentation for the exact version in use.

To keep training materials and deployment history easy to understand, this lesson prefers placing `contextFilter` directly on the changeset, where readers immediately see the change's purpose. If a team decides to place filters at the include level to avoid repetition, inspect every loaded changeset, especially when nested includes or `includeAll` are involved.

Comparison with other mechanisms:

| Mechanism | What It Decides | Example |
|---|---|---|
| **Context** | Should the change be selected in this run for the current purpose/context? | Load `@test-fixtures` only during test runs |
| **Label** | Should the change be selected by release tag, feature group, or management label? | Select changesets labeled for a specific release wave |
| **`dbms`** | Which database management system does the changeset apply to? | Dialect-specific `postgresql` SQL |
| **Precondition** | Is the database state/condition suitable for execution? | Verify a table does not exist yet, schema version, or data query |
| **`DATABASECHANGELOG`** | Has the changeset already been recorded as executed? | Prevent re-executing an ordinary changeset |

These mechanisms can affect the same changeset together. For instance, a `@test-fixtures` changeset is selected only when the matching context is enabled; yet if a precondition requires a table to exist and that table is missing, the changeset can still halt or follow `onFail`. Once a changeset has executed, changing its context normally does not turn it into a new change.

**Do not use contexts in place of DBMS checks**: running with a `postgres` context does not prove the connection uses PostgreSQL. For dialect-specific SQL, use the `dbms` attribute or an appropriate precondition. **Do not use contexts in place of database permissions**: the runner still needs to log in with an account granted the corresponding privileges.

## 7. Running and Verifying Contexts with the Liquibase CLI

Suppose `liquibase.properties` already has the JDBC URL, driver, appropriate credentials, and `changeLogFile` path. In versions supporting `--context-filter`, you can run:

```bash
# Preview planned SQL for core schema and explicitly selected demo data
liquibase --defaults-file=liquibase.properties \
  --context-filter=demo-data update-sql

# Update only after reviewing SQL and confirming the target database
liquibase --defaults-file=liquibase.properties \
  --context-filter=demo-data update
```

For a test update with fixtures:

```bash
liquibase --defaults-file=liquibase.properties \
  --context-filter=test-fixtures update-sql
liquibase --defaults-file=liquibase.properties \
  --context-filter=test-fixtures update
```

If you want to apply only the core schema and skip opt-in changes:

```bash
liquibase --defaults-file=liquibase.properties update-sql
liquibase --defaults-file=liquibase.properties update
```

When using a changelog designed with `@demo-data` and `@test-fixtures`, a run without contexts will skip those opt-in changesets. However, **if the changelog contains an ordinary `contextFilter: "dev"`**, a run passing no context can still execute that changeset. Always review the entire changelog when determining the outcome of a deployment.

### 7.1. Checks Before and After `update`

A workflow you can apply in a test environment:

1. Confirm the target database URL, schema, and account; do not rely on context names to guess the environment.
2. Run `validate` to verify changelog syntax and checksums of already-executed changesets.
3. Check the list of pending changesets with `status` (using verbose mode if supported by your version) with the exact same context filter that `update` will use.
4. Run `update-sql` with the **same filter** and review the generated SQL, especially `INSERT`, `UPDATE`, `DELETE`, and irreversible DDL statements.
5. Run `update` on the test database and verify data, schema, and history in `DATABASECHANGELOG`.
6. Repeat the command with the same context; confirm that ordinary already-executed changesets do not execute again.

Example:

```bash
liquibase --defaults-file=liquibase.properties validate

liquibase --defaults-file=liquibase.properties \
  --context-filter=test-fixtures status --verbose

liquibase --defaults-file=liquibase.properties \
  --context-filter=test-fixtures update-sql
```

Flag placement and option names can vary across CLI versions. If a command reports an unrecognized option, consult `liquibase --help` and the official documentation for your exact version rather than guessing configuration changes.

### 7.2. Verifying Execution History

After running, query the history table (for example, on a database allowing case-insensitive unquoted table/column names):

```sql
SELECT ID, AUTHOR, FILENAME, CONTEXTS, EXECTYPE, MD5SUM, DATEEXECUTED
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
```

`DATABASECHANGELOG` stores executed changesets and related metadata, including the changeset's context information. The `CONTEXTS` column reflects the context attached to the changeset in history and **should not be used as standalone proof of which runtime argument a specific job passed**. For accurate deployment auditing, also retain the applied pipeline configuration, Liquibase version, artifact, environment, and secret-scrubbed logs.

## 8. Configuring Contexts in Spring Boot

When Spring Boot runs Liquibase automatically at startup, the commonly used configuration property is `spring.liquibase.contexts`. Example for a development profile intentionally loading demo data:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/master.yaml
    contexts: demo-data
```

In a test environment, a corresponding configuration profile can select `test-fixtures`:

```yaml
spring:
  liquibase:
    contexts: test-fixtures
```

For production, do not pass all contexts by default. If all optional data uses the `@` convention, leaving contexts unconfigured prevents those changesets from being selected. Even so, configuration changes must be verified with `update-sql` and tested in an equivalent staging environment.

Note the distinction: `spring.liquibase.contexts` is a **Spring Boot property**, whereas `--context-filter` is a **Liquibase CLI argument**. Although both ultimately pass contexts to Liquibase, do not assume the CLI reads `application.yml` or that Spring Boot automatically picks up CLI arguments. Each execution path must be configured explicitly.

If CI/CD already runs a Liquibase CLI job before deploying the application, determine whether the Spring Boot application should also run Liquibase at startup. Two processes hitting the same database can contend for locks; even with Liquibase's locking mechanism, differing context configurations between the two processes can produce unpredictable execution ordering. Designate one place responsible for migrations at each deployment stage and align versions, changelogs, contexts, schemas, and credentials.

## 9. Integrating Contexts into Multi-Environment CI/CD

Design pipelines around **approved execution purposes**:

| Job | Target Database | Selected Context | Expected Result |
|---|---|---|---|
| Build/structure check | Test database or validation copy | No optional context selected | Verifies mandatory schema and changelog |
| Integration test | Database provisioned specifically for tests | `test-fixtures` | Mandatory schema and fixtures needed for tests |
| Demo | Authorized demo database | `demo-data` | Mandatory schema and demo data |
| Production migration | Production confirmed via configuration/approval | No demo/test context enabled | Mandatory schema; skips `@demo-data` and `@test-fixtures` changesets |
| Dedicated maintenance | Identified target database and approved job | `maintenance` | Adds only opt-in maintenance changes alongside any pending mandatory changes |

These rows describe **recommended conventions**, not built-in environment enforcement in Liquibase. If a production pipeline mistakenly passes `test-fixtures`, Liquibase does not inherently know it is production and reject it. Prevent such errors through pipeline controls, policies, credential isolation, SQL review, and preconditions where appropriate.

For seed data meant solely for development/testing, prefer dedicated databases, synthetic data, or anonymized data. Never rely on contexts to apply test data to production or accidentally create mock credentials that could be exploited.

Example pipeline logic:

```text
1. Select the reviewed changelog artifact
2. Validate DB URL + schema + environment permissions
3. Retrieve contexts from controlled job configuration
4. Run validate, status, update-sql with those exact contexts
5. Review SQL and confirm approval when required
6. Run update with the same artifact, contexts, and connection
7. Verify schema, data, DATABASECHANGELOG, and deployment logs
```

To avoid behavioral drift, the same job should use **a single source of context configuration** for both preview and update. If preview uses `test-fixtures` while update accidentally omits the filter, other ordinary-context changesets might be selected unexpectedly.

## 10. Contexts, Deployment Order, and Dependencies Between Changesets

Liquibase still processes eligible changesets in changelog order. When a changeset is filtered out, it may be applied in a later run if the matching context is selected and the changeset has not yet been recorded as executed.

Example:

```text
001: Create customer table        [no context]
002: Seed demo customer           [@demo-data]
003: Add customer.status column   [no context]
```

A production run without contexts may run `001` then `003`, skipping `002`. Later, a demo run on an eligible database might run `002` afterward, when the `status` column already exists. If `002`'s data assumed the old schema, the SQL might fail or violate business rules. Context **does not guarantee that the logical order of late-selected changesets remains safe**.

Therefore:

- Design optional changesets to be independent or compatible with any target schema they may encounter.
- Avoid making core schema depend on data that runs only in `@demo-data` or `@test-fixtures`.
- When seed data depends on a specific schema, verify via preconditions/tests or design the seed so it can run at the expected time.
- Inspect `update-sql` with every supported context combination, not just a single default run.
- Do not edit already-deployed changesets to fix dependencies; add new changesets and plan updates for databases with existing history.

Changes capable of impacting large volumes of data should be broken into small, observable steps. Contexts only select changesets; they do not solve multi-million-row backfills, long-held locks, DBMS transaction limits, or data-losing rollbacks.

## 11. Contexts, Rollbacks, and Checksums

**Rollback:** Once an optional changeset has run, it remains part of the database history. When it needs to be undone, choose an appropriate rollback strategy and verify its impact on data. Do not assume that removing a context from a future run will delete previously loaded demo data. A runtime filter during update is not an undo command.

Example fixture-loading changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: "020-add-test-fixture"
      author: "database-team"
      contextFilter: "@test-fixtures"
      changes:
        - insert:
            tableName: product
            columns:
              - column:
                  name: id
                  valueNumeric: 900020
              - column:
                  name: sku
                  value: "TEST-FIXTURE-020"
      rollback:
        - delete:
            tableName: product
            where: "sku = 'TEST-FIXTURE-020'"
```

Rolling back with `delete` may be fine in a controlled test database; if the record is already referenced by other tables, the delete statement can fail due to foreign keys or cause business data loss. Always test rollbacks against the expected database state.

**Checksums and history:** Liquibase identifies an ordinary changeset by `id`, `author`, and changelog path (or configured logical file path). After running, Liquibase stores execution info and checksum in `DATABASECHANGELOG`. Modifying the contents of an already-run changeset can cause checksum errors; changing the context after execution **does not turn it into a new changeset**. Some metadata edits may not affect checksums depending on the version; even so, never modify the context of an executed changeset without reviewing the full deployment impact.

When an optional changeset is discovered to have run in the wrong environment, first verify data, users, dependencies, and history records. Never delete rows from `DATABASECHANGELOG`, alter checksums, or run mass rollbacks merely to hide a configuration mistake. Design a safe compensating migration, get approval as needed, and add filter tests to prevent recurrence.

## 12. Common Mistakes and Fixes

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| Demo data runs when context is not enabled | Only `contextFilter: "dev"` was used and job passed no context | Confirm no-filter semantics; use `@demo-data` for opt-in and review preview |
| Context enabled but fixtures still do not appear | Wrong context name, changeset already ran, or precondition/DBMS filter active | Check `status`, `DATABASECHANGELOG`, logs, and the job's actual context |
| Production run skips core migration | Context mistakenly attached to a mandatory change | Review grouping; keep core schema without contexts unless clearly justified |
| CLI runs fine but Spring Boot gets a different result | `--context-filter` and `spring.liquibase.contexts` are misaligned | Compare contexts, versions, changelogs, DB URLs, and schemas across both paths |
| `--context-filter` not recognized by CLI | Liquibase version uses a different option name | Check `--help` and documentation for the exact version before changing syntax |
| Changeset selected but SQL fails | Context only filters; it does not check data or permissions | Use `update-sql`, preconditions, and test on an equivalent DBMS |
| New context enabled yet no changesets run | Changesets already ran or are no longer pending | Check `DATABASECHANGELOG` and `id`/`author`/`FILENAME` |
| Adding fixtures after some core migrations causes data errors | Optional changeset ran later than expected business order | Design fixtures compatible with the newer schema and test on databases with existing history |
| Context no longer enabled yet fixture data still exists | Turning off a filter is not a rollback | Use a separate verified cleanup/rollback plan |

## 13. Hands-On Exercise: Testing a Context Matrix

Use a PostgreSQL database or another reproducible test DBMS with a changelog containing:

1. `001-create-product`: creates the `product` table, no context declared.
2. `002-seed-demo-product`: inserts a demo product, tagged `contextFilter: "@demo-data"`.
3. `003-seed-test-fixture`: inserts a test product, tagged `contextFilter: "@test-fixtures"`.

Each run in the table below should be executed against an **independent blank database**, or recreate the database between runs; reusing a single database will leave executed-changeset history that makes results harder to compare.

| Test Run | Runtime Context | Expected Result on Fresh Database |
|---|---|---|
| A | None passed | Only `product` table exists; no demo or fixture rows |
| B | `demo-data` | `product` table and demo row exist; no fixture row |
| C | `test-fixtures` | `product` table and fixture row exist; no demo row |
| D | `demo-data,test-fixtures` | `product` table, demo row, and fixture row exist |
| E | `prod` | Only `product` table exists; non-matching `@` changesets are skipped |

While completing the exercise, perform these steps:

1. Run `validate` to verify YAML syntax and structure.
2. Run `status` and `update-sql` with the matching filter to confirm the list of selected changes.
3. Run `update` on each test database.
4. Query the `product` table and `DATABASECHANGELOG` to verify actual results.
5. Re-run with the same context and confirm ordinary changesets do not re-execute automatically.
6. Try switching context from A to B **on a separate single database**: verify changeset `002` can be applied later without re-running `001`.
7. Test rolling back the demo or fixture data after verifying the record is standalone and unreferenced by other data.

### Checklist Before Merging a Changelog Using Contexts

- [ ] Do essential schema changes run in every environment that must be supported?
- [ ] Do demo, fixture, and maintenance changesets use opt-in contexts when explicit activation is required?
- [ ] Does the team understand the **no context filter passed** rule and the effect of `@`?
- [ ] Are context names stable, clear in purpose, and configured consistently across CLI/Spring Boot/CI?
- [ ] Has `update-sql` been tested for all important context combinations?
- [ ] Are changesets that may run late compatible with the current schema?
- [ ] Is context selection kept separate from verifying DB URL/schema, access permissions, and DB state?
- [ ] Have preconditions, rollbacks, `DATABASECHANGELOG` history, and checksums been reviewed?
- [ ] Is test data restricted to appropriate databases with a dedicated cleanup/recovery plan?

**Conclusion:** Contexts group changesets by **execution purpose**, allowing the same changelog to be used across multiple workflows. The most effective design lets mandatory schema changes run consistently, places optional changes under explicit opt-in contexts, verifies with the exact same filter across `status`/`update-sql`/`update`, and always inspects migration history, preconditions, and rollbacks before deploying to critical environments. This is how contexts combine with the remaining mechanisms of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` for verifiable and reproducible deployments.
