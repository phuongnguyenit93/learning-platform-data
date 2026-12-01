# Coordinating Filters Across Changelog, Changeset, and Execution Commands

## 1. The Problem: One Changelog, Not Every Change Runs Everywhere

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase is used to manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. Hands-on goals also include verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A project often needs **a single version-controlled changelog source** while selecting only the changes appropriate for each deployment: creating shared schema everywhere, loading test data in development, running a specialized step on PostgreSQL, or enabling a new feature only for a given release wave.

Liquibase supports selecting changesets through multiple condition layers. They appear at the **changelog level when including files**, at the **changeset level when declaring attributes**, and at the **execution command level when choosing contexts/labels**. Beyond those, there are DBMS conditions, preconditions, and execution history. If you only understand each mechanism in isolation without knowing how they combine, an `update` command can execute too many changesets, miss foundational steps, or record history out of sync with actual state.

This lesson focuses on organizing and coordinating filter layers within a single deployment workflow. After completing it, you will be able to explain why a changeset is selected or excluded, design clear conditions for multiple environments, and verify the planned set of changes before allowing a pipeline to run migrations.

## 2. General Model of Changeset Selection

A practical way to reason about it is to view each changeset passing through verification steps:

```text
Root changelog
      |
      v
include / includeAll in parent changelog
      |    (inherited contextFilter and labels, if any)
      v
changeset declared in child file
      |    (contextFilter, labels, dbms)
      v
Filters on Liquibase command run
      |    (--context-filter, --label-filter; target DBMS)
      v
Reconcile DATABASECHANGELOG
      |    (not yet run, or allowed to re-run?)
      v
Preconditions and execution conditions
      |
      +---- failed / not selected --> skip, warn, or halt
      |
      v
Execute change and record history
```

This diagram illustrates cause-and-effect analysis rather than promising the exact internal execution order of every Liquibase version. Crucially, **a changeset is applied only when all relevant conditions allow it**, while Liquibase also checks deployment history. A precondition is a state check; it can halt or alter changeset handling behavior, rather than acting merely as an environment selection tag.

Three configuration layers to distinguish:

| Layer | Common Configuration | Scope of Impact | Responsibility |
|---|---|---|---|
| Parent changelog | `contextFilter`, `labels` on `include`/`includeAll` | Changesets loaded from the included file/directory | Scopes a group of migrations |
| Changeset | `contextFilter`, `labels`, `dbms`, `preConditions` | One specific changeset | Expresses conditions the change must satisfy |
| Execution command | `--context-filter`, `--label-filter`, database connection | That `update`, `status`, or `update-sql` run | Determines which environments/labels are activated |

Depending on the Liquibase version, attribute names and filter support on `include` may vary. The examples use `contextFilter` and the CLI parameter `--context-filter` common in modern Liquibase; in real deployments, verify against your active version, especially if the project previously used `context` or `--contexts`.

## 3. Context: Condition Describing Where or When a Changeset May Run

### 3.1. Declaring contextFilter on a Changeset

For example, a changeset loading mock data intended only for development:

```yaml
databaseChangeLog:
  - changeSet:
      id: 010-seed-demo-customer
      author: db-team
      contextFilter: dev
      changes:
        - insert:
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 9001
              - column:
                  name: email
                  value: demo@example.invalid
      rollback:
        - delete:
            tableName: customer
            where: "id = 9001"
```

`contextFilter: dev` describes the changeset's condition. When a run selects only the `prod` context, this changeset is typically excluded due to mismatch. When run with context `dev`, it can be selected if other conditions also pass.

**Common pitfall:** if no context filter is passed to the command, Liquibase normally still runs changesets that have a `contextFilter`, including one tagged `dev`. Attaching context `dev` alone **does not** guarantee that a misconfigured `update` command without filters will skip test data. Establish clear Liquibase invocation policies and use explicit-selection mechanisms when genuinely needed.

### 3.2. The @ Prefix Requires Context to Be Explicitly Specified

If a changeset must run only when the operator actively selects a context, you can use the `@` prefix:

```yaml
databaseChangeLog:
  - changeSet:
      id: 020-prod-one-time-adjustment
      author: db-team
      contextFilter: "@prod"
      changes:
        - sql:
            sql: "UPDATE feature_flags SET enabled = TRUE WHERE code = 'new-checkout'"
      rollback:
        - sql:
            sql: "UPDATE feature_flags SET enabled = FALSE WHERE code = 'new-checkout'"
```

Declaring `"@prod"` requires specifying the matching context during the run; if no context is explicitly selected, the changeset will not execute. This is an important difference compared to `contextFilter: prod`.

This example shows a simple UPDATE operation to illustrate syntax; the rollback is valid only if the prior value is known and has not been modified by users or other systems between deployments. For real data, verify target rows, capture prior values, and design an appropriate rollback.

### 3.3. Combining Contexts with Expressions

Context filters support expressions with logical operators such as `and`, `or`, `!` (negation), parentheses, and commas as a shorthand for OR in supported contexts. Example:

```yaml
contextFilter: "dev or test"
```

This means the changeset belongs to dev or test scenarios. A more complex condition:

```yaml
contextFilter: "(dev or test) and !legacy"
```

The intent is to select only when dev or test is present and legacy is not selected. When using negation and compound expressions, test them against actual CLI context sets. In particular, never assume changing keyword order or dropping parentheses preserves meaning.

In XML, the same intent can be expressed via attributes on `changeSet`; in JSON and YAML, use the corresponding properties on the changeset object. Formatted SQL has its own comment syntax and support scope depending on version/edition.

## 4. Label: Tagging Feature Groups or Release Waves

Contexts are commonly tied to environments or runtime scenarios, whereas **labels** can represent modules, feature groups, deployment waves, or priority tiers. This is a **design convention**; Liquibase does not force labels to carry a specific meaning.

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 030-add-checkout-column
      author: db-team
      labels: checkout-v2
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: checkout_version
                  type: varchar(20)
      rollback:
        - dropColumn:
            tableName: orders
            columnName: checkout_version
```

When running Liquibase with `--label-filter=checkout-v2`, changesets labeled `checkout-v2` can be selected if remaining conditions also pass. An unlabeled changeset is normally not excluded simply because the run specifies `--label-filter`; this is helpful for shared foundational migrations.

The runtime label filter can use logical expressions, for example:

```bash
liquibase --label-filter="checkout-v2 and !deprecated" status --verbose
```

Do not use labels to replace schema state verification or production data protection. A label expresses **the intent to select a group of changes**. It does not confirm that a table exists, data is valid, or the application is compatible. Those issues must be solved through migration sequencing, preconditions, testing, and deployment planning.

### 4.1. Context and Label Have Two Different Responsibilities

Example of a change appropriate only for production and belonging to the checkout feature:

```yaml
databaseChangeLog:
  - changeSet:
      id: 040-checkout-production-step
      author: db-team
      contextFilter: "@prod"
      labels: checkout-v2
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: checkout_ready
                  type: boolean
                  defaultValueBoolean: false
```

When an operator selects `prod` and filters by label `checkout-v2`, both condition types match. If only the label is selected without activating the `prod` context, the `@` prefix prevents the changeset from running. If `dev` is selected, the changeset fails the context match even though the label matches. The label layer and context layer must work together; neither layer automatically overrides the other.

## 5. Filters on include and includeAll in the Parent Changelog

The root changelog can load multiple child files. When filter attributes are declared on `include`/`includeAll` in supported versions, they add conditions to the **set of changesets in the loaded files**.

Suppose the layout is:

```text
db/changelog/
├── db.changelog-master.yaml
├── common/
│   └── 001-core-schema.yaml
├── seed/
│   └── 010-seed-demo.yaml
└── features/
    └── 020-checkout.yaml
```

Root changelog:

```yaml
databaseChangeLog:
  - include:
      file: common/001-core-schema.yaml
      relativeToChangelogFile: true

  - include:
      file: seed/010-seed-demo.yaml
      relativeToChangelogFile: true
      contextFilter: "dev or test"
      labels: "seed"

  - include:
      file: features/020-checkout.yaml
      relativeToChangelogFile: true
      labels: "checkout-v2"
```

Design meaning:

- Foundational changes in `common` receive no extra context/label from the root; they can run in any environment unless excluded by inner conditions or the execution command.
- Changesets in `seed/010-seed-demo.yaml` inherit the include's context filter and the include-level `seed` label.
- Changesets in `features/020-checkout.yaml` receive the group label `checkout-v2` from the include; each changeset can still declare its own additional conditions.

Adding context/labels on `include` serves to *further constrain* the included changesets without modifying the inner changeset declarations. With multi-level include trees, filters can propagate downward via condition conjunction; treat them as simultaneous conditions that must be satisfied, then verify on your exact Liquibase version with `status` and `update-sql`.

### 5.1. Combining Parent and Child Filters

Suppose `seed/010-seed-demo.yaml` contains:

```yaml
databaseChangeLog:
  - changeSet:
      id: 010-seed-demo
      author: db-team
      contextFilter: dev
      labels: sample-data
      changes:
        - insert:
            tableName: seed_marker
            columns:
              - column:
                  name: marker
                  value: "development"
```

At the root, this file is included only for `dev or test` and tagged with label `seed`. On the changeset, the context is `dev` and the label is `sample-data`. Effective conditions can be interpreted as:

```text
Effective Context = (dev OR test) AND dev
Effective Label   = seed AND sample-data
```

This means the changeset is intended for dev, and both label layers describe the change group. This is a logical representation for design reviews; how label expressions are passed on the CLI must be tested against how your active Liquibase version combines attributes. Never look at a file sitting in a `seed` folder and assume every context can run it.

### 5.2. includeAll and Directory Policies

A root changelog can set conditions for an entire directory:

```yaml
databaseChangeLog:
  - includeAll:
      path: seed-data
      relativeToChangelogFile: true
      contextFilter: "dev or test"
      labels: "seed"
```

Liquibase processes valid changelogs found in the directory via `includeAll`; attaching a filter does not replace managing file ordering, naming collisions, or resource types. When changesets have strict dependencies, explicit `include` entries are easier to review. Avoid placing plain SQL/CSV files inside an `includeAll` directory if they are not valid changelogs.

Filter configuration at the `include`/`includeAll` level is not necessarily supported identically across all Liquibase versions. Projects should pin the Liquibase version across environments, validate syntax with `validate`, and inspect the selected changeset set prior to deployment.

## 6. The dbms Filter Is Independent of Context and Label

The `dbms` attribute on a changeset restricts the target database management system:

```yaml
databaseChangeLog:
  - changeSet:
      id: 050-postgres-index
      author: db-team
      dbms: postgresql
      labels: performance
      changes:
        - sql:
            sql: "CREATE INDEX idx_orders_created_at ON orders (created_at)"
      rollback:
        - sql:
            sql: "DROP INDEX idx_orders_created_at"
```

Declaring `dbms: postgresql` makes the changeset eligible only when Liquibase connects to PostgreSQL. A command with matching context/label that connects to MySQL will still skip this changeset. The `dbms` attribute is not determined by environment names or labels; Liquibase identifies the DBMS from the database connection.

You can declare multiple DBMSs or negations in Liquibase-supported syntax, such as comma-separated strings or `!mysql`. However, for dialect-specific SQL, use simple, explicit conditions and verify on the exact target DBMS. Never use `dbms` as a substitute for context: both dev and production can run PostgreSQL while still having different requirements.

### 6.1. Combined Condition Matrix

Given a changeset with:

```yaml
contextFilter: "@prod"
labels: checkout-v2
dbms: postgresql
```

Evaluating several scenarios:

| Target Database | Selected Context | Selected Label Filter | Expected Result |
|---|---|---|---|
| PostgreSQL | `prod` | `checkout-v2` | Selected if unexecuted and other conditions pass |
| PostgreSQL | `dev` | `checkout-v2` | Not selected due to context mismatch |
| PostgreSQL | Not specified | `checkout-v2` | Not selected because `@prod` requires explicit specification |
| MySQL | `prod` | `checkout-v2` | Not selected due to `dbms` mismatch |
| PostgreSQL | `prod` | `another-feature` | Not selected due to label mismatch |

This illustrative table assumes no extra filters on include, no blocking preconditions, and the changeset has not yet run. If `--label-filter` is omitted, labeled changesets can still run; similarly, a context lacking the `@` prefix typically does not exclude a changeset when the command passes no context filter.

## 7. The Execution Command Determines the Selected Set

The changelog describes the intended scope, but **the execution command** determines which contexts and labels the environment actually selects. CLI example with modern Liquibase flags:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --context-filter=dev \
  --label-filter=seed \
  status --verbose
```

This command checks pending changesets matching the dev filter and seed label, assuming connection parameters and changelog lookup are configured. Before using in a pipeline, specify the configuration file, database URL, credentials, and appropriate search path/classpath. This example illustrates filters only and omits real connection details.

Another deployment step:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --context-filter=prod \
  --label-filter=checkout-v2 \
  update-sql
```

The `update-sql` command lets you review planned SQL before actual execution. Once reviewed, the `update` command must use **the exact same root changelog, target database, context, label, and Liquibase version** so the check represents the real run.

For expressions containing spaces or shell control characters, always use quotes:

```bash
liquibase --context-filter="prod and !legacy" --label-filter="checkout-v2 and !deprecated" status --verbose
```

The commands above are CLI syntax examples. In environments with older Liquibase versions, the context option may be `--contexts`; confirm using the documentation and help text of the installed version. In Spring Boot, context/label can be configured via `spring.liquibase.contexts` and `spring.liquibase.label-filter` depending on the supported Spring Boot version. Ensure CLI values and application configuration do not diverge in selection semantics.

### 7.1. Does Omitting Filters Mean "Do Not Run Labeled Changesets"?

No. A common misconception is "once a context or label is attached to a changeset, that change only runs when the CLI passes a filter." In reality, when no runtime filter is supplied, Liquibase generally **does not restrict** changesets merely because they carry a context or label. A notable exception is the `@` rule for contexts requiring explicit selection.

Example:

| Declared on Changeset | Run with no context/label passed | Run selecting `dev` (assuming no label filter) |
|---|---|---|
| No context, no label | Can run | Can run |
| `contextFilter: dev` | Can run | Can run |
| `contextFilter: prod` | Can run | Excluded due to context mismatch |
| `contextFilter: "@prod"` | Not selected | Not selected |
| `labels: seed` | Can run | Can run if other conditions allow |

Cells marked "Can run" mean the changeset is evaluated further against history and execution conditions—not a guarantee that its SQL will execute. Because of this behavior, pipelines should always supply explicit filters when using filters to separate environments, and use `@` for changes requiring explicit activation.

## 8. How Do Preconditions Differ from Context and Label Filters?

Context/label/dbms filters select changesets based on configuration and database type. **Preconditions** check runtime state: whether a schema object exists, whether data satisfies a condition, whether the DBMS matches, or whether an earlier changeset has been recorded.

For example, a changeset that should run only when the source table already exists:

```yaml
databaseChangeLog:
  - changeSet:
      id: 060-add-order-constraint
      author: db-team
      contextFilter: "@prod"
      labels: "hardening"
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: orders
        - columnExists:
            tableName: orders
            columnName: customer_id
      changes:
        - addNotNullConstraint:
            tableName: orders
            columnName: customer_id
            columnDataType: bigint
```

Operational logic:

1. The changeset is selected by `prod` context, label, and DBMS.
2. When the changeset is processed, preconditions check the table and column.
3. If conditions are missing, `onFail: HALT` stops the update process.
4. If conditions pass, Liquibase proceeds to add the constraint; actual execution can still fail if existing data contains NULL values.

The `columnExists` precondition **does not prove** every `customer_id` value is non-NULL. Before adding the constraint, inspect and backfill data if necessary. That is why filters, preconditions, and data verification cannot substitute for one another.

### 8.1. onFail Behaviors

Common behaviors at the changeset level:

- `HALT`: stops the migration; appropriate for mandatory prerequisites.
- `WARN`: warns and continues per Liquibase's mechanism.
- `CONTINUE`: skips the changeset on the current run; can be retried later.
- `MARK_RAN`: skips executing the body yet marks the changeset as ran in history.

`MARK_RAN` is appropriate only when the target state is already equivalent to the desired result. Using it merely to make a pipeline "green" when a column or constraint is still missing creates a gap between history and the actual schema. `onError` handles errors occurring during precondition evaluation, unlike `onFail` when evaluation returns false.

Changelog-level preconditions have a different scope and set of supported behaviors than changeset-level preconditions. Distinguish their purpose: global preconditions verify conditions for applying the entire changelog; changeset preconditions verify conditions for a specific change.

## 9. DATABASECHANGELOG History Still Decides Re-Execution

Filters affect only the **set of changesets considered** during a run. An eligible changeset that is already recorded in `DATABASECHANGELOG` is normally skipped on subsequent `update` runs.

Changeset identity is defined by `id`, `author`, and the changelog's logical path. The `DATABASECHANGELOG` table stores these identifiers along with the checksum and execution timestamp/type. Example query to inspect history:

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

Suppose a `contextFilter: dev` changeset once ran on the production database because the pipeline forgot to pass a filter. Adding `--context-filter=prod` to the pipeline afterward prevents inappropriate selections in future runs, yet **does not automatically undo** the already-executed change. You must inspect actual schema/data state and design a compensating migration or proper rollback.

Similarly, changing a context/label does not cause Liquibase to automatically re-run a previously applied changeset. Attributes such as `runAlways` or `runOnChange` have their own re-run rules; do not use them to patch over a filter selection mistake. Checksums help detect modifications to content recorded in history, rather than protecting against every context/label logic issue.

An important rule: **do not modify historical deployed changesets just to change release intent**. If a new operation is needed in production or a new data step is needed for testing, create a new changeset with appropriate identifiers and filters. When adjusting filters on an old changeset is unavoidable, evaluate its impact on databases with different histories and verify checksum behavior in your Liquibase version.

## 10. Filter Coordination Scenarios in Multi-Environment Projects

### 10.1. Shared Migrations Across All Environments

Foundational structural changes such as creating tables or adding columns needed by every environment should be placed in the shared group, avoiding `dev`/`prod` contexts when unnecessary. This prevents dependent changesets from hitting missing tables in an environment due to a missing context.

```yaml
databaseChangeLog:
  - include:
      file: common/001-create-orders.yaml
      relativeToChangelogFile: true
```

Do not attach a filter merely because a folder name mentions an environment. Place filters according to the actual requirements of the change.

### 10.2. Test Data Intended Only for Dev and Test

Mock data must be separated from the shared schema. You can use `include` with `contextFilter: "dev or test"` and label `sample-data`. At the same time, pipelines must always pass the appropriate context; if you want to block execution when filters are forgotten, consider explicit safeguards, expression tests, and command orchestration. Never rely solely on a changeset "having context dev" to protect production.

Define idempotent seed data where possible, using keys that do not collide with business data and scoping rollbacks accurately. If a seed poses a risk of corrupting data, consider separating it into its own pipeline with an environment confirmation step.

### 10.3. Intentional Production Changes

A one-time data correction in production can be tagged with `contextFilter: "@prod"` and label `data-fix-2026`. The production pipeline must explicitly select `prod` and review changesets carrying the relevant label.

This case needs additional preconditions or SQL checks to protect data state; `@prod` only confirms context selection and does not prove the runner selected the right database URL. A command carrying context prod while pointing at dev can still apply changes on dev. Connection details and secrets must be governed separately.

### 10.4. PostgreSQL-Only Changes

Mark `dbms: postgresql` if the SQL uses PostgreSQL syntax. Context/label conditions can still apply simultaneously if the change is intended only for a specific deployment wave. Never treat `dbms` as an environment name: staging can also run PostgreSQL just like production.

### 10.5. Feature-by-Feature Rollout

One shared schema can serve as the foundation for two feature flags. Schema-expansion changes can run in the common group for application compatibility, while feature-enabling steps or specialized data loads carry separate labels. When planning rollbacks, recognize that filtering labels during deployment does not automatically create dependency relationships between changesets; ordering and compatibility must be designed directly.

## 11. Spring Boot and CI/CD: Where to Place Filters to Avoid Configuration Drift

With Spring Boot's built-in Liquibase integration, the root changelog is typically configured via `spring.liquibase.change-log`. Example:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    contexts: dev
    label-filter: seed
```

The configuration above illustrates how to set filters in the application; property names may vary by Spring Boot/Liquibase version, so verify actual property binding when upgrading. In multi-profile setups, per-environment configs or environment variables can be used, provided the root changelog and selection logic remain consistent.

With CI/CD, one way to organize is a dedicated migration step:

1. The pipeline resolves the target database and credentials from a secret store.
2. Select the built and tested changelog version.
3. Declare context/label based on environment or release wave; never leave values unintentionally blank.
4. Run `validate` to check changelog structure.
5. Run `status --verbose` with the exact filter to inspect the pending set.
6. Run `update-sql` with the exact filter, connection, and DBMS to review SQL.
7. Only when the change set matches expectations, run `update` using the same configuration.
8. Reconcile `DATABASECHANGELOG` and inspect schema/data state after migration.

If both Spring Boot auto-migration and a CI/CD pipeline job run migrations, align on primary ownership to avoid overlapping deployment windows. Liquibase uses `DATABASECHANGELOGLOCK` to coordinate concurrent processes, yet locking cannot fix a mistaken context or database selection.

You can maintain a transparent operational configuration table:

| Environment | Passed Context | Label Used When Needed | Characteristics |
|---|---|---|---|
| Local development | `dev` | `seed` | Test data can be selected |
| Integration test | `test` | `seed` or `integration` | Tests full scenarios using a dedicated database |
| Staging | `staging` | Release wave label | Simulates production migration |
| Production | `prod` | Approved label | Controls the changeset set and planned SQL |

This table shows **illustrative conventions**, not mandatory Liquibase context names. Real values must match the contexts/labels declared in your changelogs. Unfiltered changes can still appear across multiple environments; that is usually the intended behavior for foundational schema.

## 12. Filter Coordination Errors and Diagnostics

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| Dev data runs in production | Pipeline omitted context filter; changeset only declared `dev` without requiring explicit selection | Inspect actual command, effective context, and history |
| Changeset does not run despite matching label | Context on changeset or include does not match; `@` not selected; DBMS differs | Reconcile all three filter layers and target database |
| Schema missing prerequisite table | Table-creating changeset was filtered out, while dependent changeset was selected | Check include/context/labels of both steps, not just the failing step |
| Selected a different label yet change still ran | Changeset has no label or filter was not passed | Check actual attributes and command arguments |
| Staging and production show different pending sets | `DATABASECHANGELOG` history, filters, or DBMS differ | Compare ID/AUTHOR/FILENAME, context/label, and connections |
| Precondition reports HALT despite matching filter | Schema/data state does not meet condition | Check the condition and prerequisite migration steps |
| Executed changeset does not re-run when context changes | History already recorded the changeset; filters do not control replay | Inspect `DATABASECHANGELOG`; design an additional changeset if needed |
| `status` and `update` yield different results | Different root changelog, DBMS, connection, context, label, version, or history changed in between | Compare full configurations and logs of each command |

When diagnosing, start from a specific changeset and answer in order: *Which file is it in? Which filters included that file? What conditions are on the changeset? Which filters did the command pass? Which DBMS and database does the connection reach? Is the changeset already in history? Do preconditions pass?* This finds the root cause instead of blindly removing filters until the migration runs.

## 13. Pre-Execution Analysis Exercise

Given a root changelog:

```yaml
databaseChangeLog:
  - include:
      file: common/001-schema.yaml
      relativeToChangelogFile: true
  - include:
      file: seed/002-demo.yaml
      relativeToChangelogFile: true
      contextFilter: "dev or test"
      labels: seed
```

`common/001-schema.yaml` contains a changeset with no context or label declared. `seed/002-demo.yaml` contains one changeset with `contextFilter: dev`, `labels: demo`, not yet recorded in history. Assume the target database is PostgreSQL and there are no other conditions.

**Question A:** A run selects context `dev` and a label filter matching both labels in the seed group—which changes are considered? **Hint:** the shared changeset is still considered; the seed changeset satisfies both the include and changeset contexts and must also match the effective label logic.

**Question B:** What happens if a run selects only context `test`? **Hint:** the shared changeset is still considered. The seed changeset has context `dev`, so it does not satisfy both parent and child layers even though the include allows `test`.

**Question C:** Is a run specifying no context or label guaranteed to exclude the seed? **Answer:** No. Ordinary contexts/labels do not self-protect when filters are omitted, so design explicit activation or block missing configuration in the pipeline.

**Question D:** If the shared schema file already ran yesterday, will the table be created again? **Answer:** Usually not. Liquibase checks `DATABASECHANGELOG` and skips validly recorded changesets unless a re-run mechanism is configured.

You can use `validate`, `status --verbose`, and `update-sql` in a test environment to verify these conclusions on your current Liquibase version. Never run `update` against a real database merely to test filter expressions.

## 14. Review Checklist for Coordinated Filters

- [ ] Root changelog and `include`/`includeAll` entries have clear ordering, paths, and filters.
- [ ] Contexts (scenarios/environments) and labels (feature groups/releases) are clearly distinguished.
- [ ] Context/label expressions use proper parentheses and operators, verified on the active Liquibase version.
- [ ] Reviewed how conditions from `include` and changesets combine.
- [ ] Foundational changesets are not filtered out while dependent changesets still run.
- [ ] Migrations requiring explicit activation have appropriate safeguards, such as `@prod` context and pipeline guards.
- [ ] Runtime context/label values are not unintentionally left blank.
- [ ] `dbms` attribute matches the actual DBMS; dialect-specific SQL is tested on the right DBMS.
- [ ] Preconditions verify necessary state with safe `onFail` behavior.
- [ ] Inspected the target environment's `DATABASECHANGELOG` history rather than guessing from another environment.
- [ ] `status`, `update-sql`, and `update` consistently use the same root changelog, filters, database, and version.
- [ ] Rollbacks or compensating migrations are prepared for critical data/constraint changes.
- [ ] Investigation procedures exist for when a changeset is unexpectedly skipped or executed.

Coordinating filters across the changelog, changeset, and execution commands is the problem of designing **the set of changes permitted to be applied**. The parent changelog scopes groups, changesets describe individual conditions, execution commands activate selections per environment, and DBMS, preconditions, and deployment history determine actual runtime eligibility. A solid design ensures the planned changeset set can be explained, verified before updating, and traced after deployment.
