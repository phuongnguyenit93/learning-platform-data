# Limiting Customization to Keep Migrations Inspectable and Maintainable

In the **Extensions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, customization helps Liquibase accommodate differences across DBMS engines and project-specific needs. However, each customization layer introduces another place holding logic, another dependency set, and another failure surface. If changelogs rely too heavily on dynamic SQL, custom changes, hand-written preconditions, unmanaged extensions, or implicit environment-based rules, reviewers struggle to predict how the database will change and operations teams struggle to reproduce results.

The scope of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** is mastering how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history—practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on placing boundaries on customization so those principles continue to hold as the project scales.

Full orientation of the curriculum: Master how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history. Practice verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

Guiding principle: **choose the simplest representation that accurately satisfies the requirement**—prefer standard change types with clear semantics, keep engine-specific SQL tightly scoped, build extensions only when genuinely needed, and test all custom behavior across supported DBMS/versions.

## 1. Why Limit Customization?

A maintainable migration must tell reviewers:
- What the schema looks like before the change.
- What the expected schema looks like after the change.
- Which changeset produces the change.
- Which preconditions must hold before execution.
- Which SQL executes on each DBMS.
- How recovery works or what the rollback limits are.
- Which tools and extensions must be present to run the migration.

Excessive customization obscures those answers. For instance, a custom change might read environment variables, call external APIs, query multiple tables, generate SQL dynamically, and update data. Reading the changelog alone is then no longer enough to understand the outcome; reviewers must also inspect Java code, configuration, dependencies, external services, and deployment mechanics.

Common consequences:
- Reviewers cannot see the full change inside one diff.
- Local, CI, and production generate different SQL.
- One DBMS succeeds while another lacks an equivalent implementation.
- Upgrading Liquibase breaks extension compatibility.
- Rollbacks are unreproducible because custom logic depends on external state.
- It becomes unclear what checksums and history actually represent.
- Operators must understand excessive internal details just to troubleshoot incidents.

Not all customization is bad. DBMS-specific SQL or an extension can be the right choice when standard change types cannot express the requirement. What must be avoided is turning exceptions into the default habit.

## 2. Priority Order When Choosing an Implementation Approach

Use the following decision hierarchy:

| Priority | Representation | When to Use |
|---|---|---|
| 1 | Standard Liquibase change type | Common changes supported on target DBMS engines |
| 2 | Standard attributes of a change type | Configuring names, schemas, constraints, defaults, or rollbacks |
| 3 | Preconditions / context / label / `dbms` | Explicit execution conditions or scope restrictions |
| 4 | Plain SQL in a changeset | Syntax needed that change types cannot express |
| 5 | `modifySql` or DBMS-specific SQL | Narrow adjustments for a specific engine |
| 6 | Custom change / extension | Genuinely reusable logic that is tested, packaged, and operated |
| 7 | Dedicated migration tool or app job | Complex, long-running data logic needing orchestration beyond a changeset |

This is an evaluation priority order, not a rigid ban. Clear SQL can be easier to review than an overly generic custom extension. A dedicated backfill job can be far safer than a changeset trying to process millions of rows during startup.

Before picking a more complex tier, document what standard change types lack, why simple SQL is insufficient, and whether customization benefits outweigh operational costs.

## 3. Prefer Standard Change Types

Standard change types let changelogs express intent rather than tying tightly to one DBMS's syntax. Common examples:

- `createTable`, `dropTable`.
- `addColumn`, `dropColumn`, `renameColumn`.
- `addPrimaryKey`, `addForeignKeyConstraint`.
- `addUniqueConstraint`, `addNotNullConstraint`.
- `createIndex`, `dropIndex`.
- `insert`, `update`, `delete`.
- `loadData` or `loadUpdateData`.
- `createView` or view modifications as supported by your version.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-001-add-customer-status"
      author: "team-db"
      changes:
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: status_code
                  type: VARCHAR(24)
                  constraints:
                    nullable: true
~~~

The intent is stated directly: add a nullable column to the `customer` table. Liquibase generates SQL suited to the connected database.

Standard change types do not automatically guarantee identical semantics for every attribute across every DBMS. Check documentation and generated SQL for your exact Liquibase version, JDBC driver, and DBMS. Where an attribute is unsupported or behaves differently, handle that difference intentionally.

## 4. Avoid Wrapping Standard Change Types in Unnecessary Custom Changes

An anti-pattern is writing a custom Java class merely to invoke an operation Liquibase already supports via a standard change type.

For instance, if you only need to create a table, a custom extension adds no meaningful value over `createTable`. It forces everyone to:
- Read a Java implementation.
- Install the exact extension version.
- Package the class into runtimes.
- Manage classpaths in both CLI and Spring Boot.
- Maintain custom error handling and rollback code.
- Maintain tests for already built-in behavior.

Consider a custom change only when logic cannot be expressed cleanly via standard change types, SQL, or normal data jobs. If custom code merely shortens a few lines of YAML while adding dependencies and hindering inspection, stay with the standard approach.

## 5. Keep Changesets Small and Single-Purpose

A changeset should represent a single reviewable and verifiable step. Avoid bundling unrelated kinds of work into one oversized changeset.

Hard-to-maintain example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-100-everything"
      author: "team-db"
      changes:
        - createTable:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: status_code
                  type: VARCHAR(24)
        - sql:
            sql: UPDATE app.customer SET status_code = 'ACTIVE'
        - createIndex:
            schemaName: app
            tableName: customer
            indexName: ix_customer_status
            columns:
              - column:
                  name: status_code
~~~

This example bundles table creation, column addition, backfill, and index creation. If one step fails, reviewers must untangle transaction/DDL behavior and each object's state.

Better split into:
1. Create the table.
2. Add columns or schema adjustments.
3. Backfill data, if applicable.
4. Create constraints/indexes after data satisfies preconditions.

You do not need one changeset per line of YAML. Boundaries should align with intent, dependencies, rollbackability, and post-run verification.

## 6. When to Use Plain SQL?

Plain SQL is reasonable when:
- Standard change types do not support the needed syntax.
- An expression or DBMS-specific feature is required.
- A specific operation needs tuning based on measurements.
- Calling a routine or performing an action change types cannot express.

PostgreSQL expression index example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-010-customer-email-lower-index"
      author: "team-db"
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX ix_customer_email_lower
              ON app.customer (lower(email))
      rollback:
        - sql:
            sql: |
              DROP INDEX IF EXISTS app.ix_customer_email_lower
~~~

This is PostgreSQL-specific SQL. If the system supports multiple DBMS engines, provide corresponding implementations and verify they uphold the same business rule. Never simply omit the `dbms` attribute and hope other engines understand the syntax.

When using plain SQL:
- State the DBMS and rationale.
- Scope each changeset to a single purpose.
- Explicitly qualify schemas/objects.
- Review `delimiter`, `splitStatements`, and `stripComments` for multi-statement scripts.
- Verify DDL transaction behavior.
- Declare rollback or explain why reversal is impossible.
- Run `update-sql` and integration tests on real engines.

## 7. Scoping Engine-Specific SQL with `dbms`

If a changeset applies only to one DBMS, declare `dbms` at the changeset level:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-020-postgresql-extension"
      author: "team-db"
      dbms: postgresql
      changes:
        - sql:
            sql: CREATE EXTENSION IF NOT EXISTS pgcrypto
~~~

This prevents sending PostgreSQL SQL to MySQL or SQL Server. However, a changeset filtered out on another DBMS will not create an equivalent object there. If later changesets depend on that object, provide a corresponding branch or explicit dependency condition.

Rules:
- Each DBMS branch keeps a stable ID/author/filename.
- Engine-specific SQL appears only inside engine-scoped changesets.
- Branches fulfill the same schema/data contract when required by the app.
- Tests verify the intended branch runs and other branches skip intentionally.
- Inspect `DATABASECHANGELOG` on every DBMS.

Never use a `dbms` filter to hide a broken migration on an engine still in your support matrix. If an engine is no longer supported, update the support policy explicitly.

## 8. Use `context` and `label` for Their Intended Purpose

Contexts and labels select changeset groups by environment or release scope. They are not general-purpose tools to hide errors or replace `dbms`.

Example seed meant strictly for development:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-030-dev-demo-customer"
      author: "team-db"
      contextFilter: dev
      changes:
        - insert:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 9001
              - column:
                  name: email
                  value: demo@example.invalid
~~~

Principles:
- `context` describes execution purpose/environment.
- `label` typically selects release or feature groups.
- `dbms` restricts database engines.
- Preconditions verify database state prior to execution.

Do not create redundant contexts like `dev-local`, `dev-ci`, `dev-test` unless they represent genuine migration differences. The more complex the filter setup, the higher the risk an environment misses changesets.

Every pipeline should apply predictable, logged filters. Run `validate`/`status`/`update-sql` with the exact contexts/labels before `update`.

## 9. Keep Preconditions Short, Clear, and Verifiable

Preconditions guard migration assumptions. Example checking table existence before adding a column:

~~~yaml
preConditions:
  - onFail: HALT
  - tableExists:
      schemaName: app
      tableName: customer
~~~

Good preconditions:
- Verify a necessary assumption.
- Use built-in checks when sufficient.
- Return clear, diagnostic messages.
- Specify appropriate `onFail`/`onError` behavior.
- Never mutate data.
- Never depend on external services.
- Execute quickly and repeatably.

Avoid preconditions that:
- Scan huge tables on every startup.
- Call HTTP/APIs or touch the filesystem.
- Read current wall-clock time to decide migration content.
- Depend on uncontrolled environment variables.
- Produce side effects or alter schemas.
- Catch broad exceptions and treat them as passing.

If large data validation is needed before adding a constraint, run a dedicated validation step in the pipeline/data job. Once that passes, a lightweight precondition can confirm the final state right before migration.

## 10. Avoid Using `MARK_RAN` to Mask Ambiguous State

`onFail: MARK_RAN` marks a changeset as processed even though its changes did not run. While useful in carefully designed baselining workflows, it is dangerous when used to paper over unexpected database states.

For example, never use `MARK_RAN` merely because a table already exists. That table might have:
- Different column types.
- Missing constraints.
- Wrong indexes.
- Unbackfilled data.
- Different owners/grants.
- Wrong schema.

If an object exists due to out-of-band changes outside Liquibase, reconcile its actual structure and follow an approved baseline/reconciliation procedure. Never use `MARK_RAN` just to turn a pipeline green.

## 11. Limit `modifySql`

`modifySql` adjusts generated SQL for a specific DBMS or condition. It is useful when only a small tweak to change-type-generated SQL is needed.

Illustrative example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-040-create-audit-table"
      author: "team-db"
      dbms: postgresql
      changes:
        - createTable:
            schemaName: app
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
      modifySql:
        - append:
            value: " TABLESPACE fast_storage"
~~~

This example makes sense only if the generated syntax and append position fit the target DBMS/DDL. Inspect generated SQL; never apply blindly.

Recommended limits:
- Use only for small, predictable adjustments.
- Specify `dbms` if syntax is engine-dependent.
- Avoid broad regex replacements that can unintentionally alter SQL statements.
- Never rewrite SQL per environment using arbitrary string manipulation.
- Test before/after SQL output.
- If `modifySql` logic grows complex, consider clearer dedicated SQL.

Never use `modifySql` to turn a portable changeset into an unreadable SQL templating system.

## 12. Use Explicit `include` for Critical Changelogs

A master changelog with explicit `include` entries lets reviewers see execution order directly:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-create-customer-index.yaml
      relativeToChangelogFile: true
~~~

`includeAll` can be convenient when directories hold many changelogs managed under strict conventions. However, it makes load order and included files depend on directory scanning, filters, and naming rules. Verify how your Liquibase version sorts files and never rely on arbitrary filesystem ordering.

Limits on `includeAll`:
- Use only in directories with strict naming conventions.
- Never mix release, demo, and experimental changelogs.
- Never leave temporary or backup files inside scanned directories.
- Verify effective ordering via `validate`/`status`/`update-sql`.
- Test that packaged artifacts contain only intended changelogs.

For critical or strictly ordered migrations, explicit `include` entries are usually far easier to review.

## 13. Keep Parameter Substitution Under Control

Parameters help reuse changelogs, such as schema names:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-050-create-audit"
      author: "team-db"
      changes:
        - createTable:
            schemaName: "${appSchema}"
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Parameter configuration must be managed per environment outside source files. Still, parameters can alter migration targets.

Rules:
- Use parameters only for configuration values that genuinely vary.
- Schema/identifier values must belong to an allowlist.
- Never use parameters for passwords/tokens.
- Never source values directly from requests or end users.
- Never assemble dynamic SQL from untrusted input.
- Log non-sensitive parameters in deployment records.
- Review `update-sql` after substitution.
- Test all supported valid parameter values.

If every environment uses the exact same schema, do not parameterize it merely for "flexibility." Every config variable multiplies test combinations.

## 14. Restrict Environment-Dependent Logic

A changelog may deploy across development, staging, and production. Changeset contents should describe reproducible schema/data changes rather than branching dynamically on host machine state.

Avoid:
- Reading hostnames to select schemas.
- Using execution timestamps to name objects.
- Calling external services to decide DDL.
- Using unpackaged local files.
- Generating random changeset IDs or table names.
- Guessing environments by probing URLs arbitrarily.
- Hidden branching logic invisible to changelog reviewers.

Express environment differences through declared configs, reviewed contexts/labels, or deployment orchestration. Every configuration combination must be tested and recorded.

## 15. When Is a Custom Extension Truly Necessary?

A custom extension can be justified when:
- A domain change type repeats frequently.
- Complex logic cannot be safely expressed via SQL or standard change types.
- Consistent behavior must integrate with a supported Liquibase API.
- Multiple projects share the extension under a dedicated maintenance owner.
- It can be tested across all target DBMS/versions.

Reasonable candidates:
- An internal change type standardizing creation of a product-specific object pattern.
- A specialized precondition inspecting metadata unsupported by standard checks.
- A custom SQL generator implementing repeatable, broadly reviewed and tested rules.

Do not write an extension solely to:
- Wrap a `CREATE TABLE` statement.
- Replace a simple `UPDATE`.
- Read an environment variable.
- Shave a few lines of YAML.
- Bypass preconditions or checksums.
- Perform a one-off operation.

Before building, compare total cost of ownership: coding, testing, releasing, compatibility maintenance, documentation, support, and operations.

## 16. Designing Boundaries for Custom Changes

When a custom change is necessary, keep its contract narrow:
- Declare inputs explicitly in the changelog.
- Never read hidden config outside declared parameters.
- Never make network calls or depend on external services during migration.
- Never open ad-hoc transactions outside the designed mechanism.
- Never modify `DATABASECHANGELOG` directly.
- Never manage locks manually.
- Never generate changeset IDs dynamically.
- Emit clear errors on invalid inputs.
- Implement rollback or explicitly declare irreversibility limits.
- Test happy paths, failure paths, and re-runs.

A custom change must not silently modify objects outside its documented scope. If multi-step work is needed, consider splitting into standard changesets or a separate job with observable state.

## 17. Packaging and Versioning Extensions

Extensions run inside Liquibase's execution environment. If an extension exists in the Spring Boot runtime but is missing from the CLI migration job, the same changelog can pass in the app and fail in the pipeline.

Manage carefully:
- Extension artifact and version.
- Liquibase API version the extension depends on.
- Java runtime.
- JDBC driver and DBMS.
- Service discovery/extension loading configuration if required by the API.
- Transitive dependencies.
- How the extension enters both CLI and Spring Boot classpaths.
- Compatibility matrix.
- Extension upgrade and rollback procedures.

Pin extension and Liquibase versions. Never run an extension built against a newer API on an older Liquibase runner without testing. Before upgrading, run representative changelogs across all supported DBMS engines.

Never download extensions from dynamic URLs during production migrations. Artifacts must be vetted, archived, and promoted just like application dependencies.

## 18. Testing Extensions and Customizations

A custom extension requires layered testing:

| Layer | What It Verifies |
|---|---|
| Unit tests | Input validation, transformation logic, error handling |
| Serialization / parsing | Changelogs declaring custom properties parse cleanly |
| Generated SQL | Emitted SQL matches each DBMS |
| Integration tests | Execution against real databases |
| Rollback tests | Reversal works or limitations are enforced |
| Repeatability | Re-runs cause no unexpected side effects |
| Compatibility | Works across supported Liquibase/Java/driver versions |
| Packaging | Both CLI and Spring Boot load the extension accurately |
| Failure tests | Mid-run errors leave no ambiguous state |

Testing on H2 does not substitute for real DBMS testing. If an extension generates SQL for PostgreSQL, MySQL, or SQL Server, each engine needs dedicated integration tests.

For custom preconditions, test `true`, `false`, and exceptions when querying metadata. For custom changes, test empty inputs, boundary data, missing privileges, timeouts, and rollbacks.

## 19. Keep Large Backfill Logic Out of Generic Extensions

A custom change can look tempting because it lets you wrap a data loop. Yet large backfills require:
- Batch sizing.
- Checkpointing/resume.
- Retries and idempotency.
- Throttling.
- Bounded lock and transaction durations.
- Progress metrics.
- Per-row error reporting.
- Pause and resume controls.
- Post-conversion data verification.

If an extension lacks these capabilities, it creates an opaque block inside the migration run. For large datasets or complex business logic, a dedicated job is usually far easier to operate.

Liquibase can still manage schema milestones before/after the job—such as adding a column, checking conditions, and adding constraints once the backfill finishes. Job state should be recorded externally under an auditable process.

## 20. Do Not Use Preconditions to Replace Complex Business Validation

Preconditions should verify lightweight conditions immediately prior to migration—not become a full-table data validation suite.

Example quick check for remaining NULL rows:

~~~yaml
preConditions:
  - onFail: HALT
  - sqlCheck:
      expectedResult: "0"
      sql: |
        SELECT COUNT(*)
        FROM app.customer
        WHERE status_code IS NULL
~~~

On large tables, full-table `COUNT(*)` queries can consume significant resources or run slowly. You can run a validation job beforehand and keep a narrower check inside the changeset depending on consistency needs, while ensuring no writer produces invalid rows between validation and migration.

Never write custom preconditions that call REST services, read local files, or check human approvals. Those checks belong in pipeline/release gates, not database state evaluated by Liquibase.

## 21. Keep Rollbacks Clear and Honest

Customization often complicates rollbacks. A changeset containing custom code must answer:
- Can rollback reconstruct previous data?
- Is undo ordering faithful to dependencies?
- Are there non-database side effects?
- What happens if custom code runs partially and fails?
- Can an older extension version roll back a newer artifact?
- Is a separate recovery job needed?

Never declare a fake rollback just to satisfy formalities. If a change is irreversible, explicitly document its limits and forward-fix/restore plan.

Example `addColumn` with `dropColumn` rollback:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-060-add-customer-note"
      author: "team-db"
      changes:
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: note
                  type: VARCHAR(500)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: customer
            columnName: note
~~~

This rollback deletes any data written into `note`. It is safe only if losing that data is acceptable or backups/forward recovery exist. A concise rollback does not imply a safe rollback.

## 22. Keep Changesets Immutable and Manage Checksums

Once a changeset has run in any shared environment, never edit its contents to change behavior. Liquibase stores checksums in `DATABASECHANGELOG`; altering content triggers validation checksum mismatches.

Customization must not be used to bypass immutability rules:
- Never alter a custom extension implementation and assume old changesets retain identical semantics.
- Never alter default parameters so the same artifact produces different schemas silently.
- Never arbitrarily rename logical paths, IDs, or authors.
- Never use `clear-checksums` to hide source drift.
- Never use `validCheckSum` as a substitute for migration review.

When logic must change, create a new changeset or a new extension version with tested migrations/releases. Pin artifacts and dependencies so history remains explainable.

## 23. Control `includeAll`, Naming, and Discovery

`includeAll` causes any file added to a directory to automatically join the changelog. While convenient, it is also a source of implicit changes.

Limits:
- Directories contain only release-ready changelogs.
- Naming and ordering conventions are documented.
- No backup, draft, or experimental files reside in the directory.
- File additions/removals undergo code review.
- CI confirms the exact list of loaded changesets.
- Never rely on unguaranteed filesystem ordering.
- Prefer explicit `include` for tightly dependent steps.

Never move already-deployed changelogs without understanding the impact on `FILENAME` and identity. If changing logical paths is necessary, use version-supported mechanisms and verify history before/after.

## 24. Avoid Dynamic SQL and Uncontrolled Identifiers

Dynamic SQL can emit varying statements from the same changelog, complicating review and increasing risks of injection or targeting the wrong schema.

Never:
- Concatenate table names from user input.
- Pass request values into parameter substitution.
- Use arbitrary environment variables to construct SQL.
- Auto-scan an entire schema and mutate every object found.
- Execute SQL fetched from unverified downloads.
- Generate random changeset or object names.

If identifiers vary across environments, use an allowlist and inspect generated SQL. If managing many tenants/schemas, consider a provisioning mechanism with clear contracts and separate auditing rather than brittle, customized changelogs.

## 25. Criteria for Evaluating a Customization

Before approving, answer these questions:

| Question | Acceptable Indicator |
|---|---|
| Can standard change types handle it? | Tried and documented exact limitations |
| Is plain SQL sufficient? | Short, DBMS-scoped, easily reviewable SQL |
| Is the customization reusable? | Multiple real use cases, not premature abstraction |
| Is it deterministic? | Same artifact/config yields identical change intent |
| Is it tested? | Unit, generated SQL, and integration tests |
| Is rollback/recovery defined? | Behavior proven or limits explicitly documented |
| Is there an owner? | Responsible team and support window defined |
| Is version compatibility clear? | Liquibase/Java/DBMS matrix documented |
| Is it observable? | Logs, metrics, errors, and progress are traceable |
| Does it hinder reviewers? | Value outweighs reading and operational overhead |

Without an owner, tests, and an upgrade process, a custom extension becomes an unmanaged dependency. Never ship it to production simply because it works on a developer workstation.

## 26. Example Maintainable Changelog Layout

A clean organizational layout:

~~~text
db/changelog/
  db.changelog-master.yaml
  schema/
    001-create-reference-tables.yaml
    002-create-customer.yaml
  changes/
    20261120-add-customer-status.yaml
    20261121-create-customer-index.yaml
  dbms/
    postgresql/
      20261122-customer-expression-index.yaml
    mysql/
      20261122-customer-normalized-index.yaml
  data/
    payment-status.csv
~~~

Master changelog with explicit include order:

~~~yaml
databaseChangeLog:
  - include:
      file: schema/001-create-reference-tables.yaml
      relativeToChangelogFile: true
  - include:
      file: schema/002-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/20261120-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/20261121-create-customer-index.yaml
      relativeToChangelogFile: true
  - include:
      file: dbms/postgresql/20261122-customer-expression-index.yaml
      relativeToChangelogFile: true
  - include:
      file: dbms/mysql/20261122-customer-normalized-index.yaml
      relativeToChangelogFile: true
~~~

In practice, each DBMS-specific changeset needs a `dbms` filter or equivalent restriction so only the right engine executes it. Directory structure is purely organizational; it does not restrict DBMS execution automatically.

Do not nest directories so deeply that finding changesets becomes tedious. Organize by purpose and dependency, keeping the master changelog easy to read.

## 27. Reviewing Customizations in CI/CD

A pipeline can enforce these gates:

1. Verify YAML/XML/JSON changelogs parse cleanly.
2. Run `liquibase validate`.
3. Verify includes and dependencies.
4. Run tests on supported DBMS/versions.
5. Generate `update-sql` for each engine and filter.
6. Review engine-specific SQL and `modifySql`.
7. Check extension/dependency versions.
8. Run integration migrations on isolated databases.
9. Verify rollback or forward recovery.
10. Archive artifact digests, SQL previews, and test results.
11. Promote only approved artifacts.

Illustrative commands:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Commands must run with environment-appropriate changelogs, URLs, drivers, contexts/labels, and parameters. Never substitute PostgreSQL output for SQL Server or MySQL SQL.

The pipeline should fail if an extension is missing, versions mismatch, a custom change fails to load, or any DBMS in the support matrix fails.

## 28. Diagnosing Over-Customization

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Works in CLI, fails in Spring Boot | Extension on one classpath but missing from the other | Compare dependency/runtime classpaths |
| One DBMS fails at parse time | SQL or extension unsupported on that engine | Check `dbms` filters and compatibility matrix |
| SQL differs between local and CI | Mismatched parameters/profiles/filters | Log effective config and inspect `update-sql` |
| `includeAll` loads unexpected files | Discovery folder contains drafts/backups | Separate folders and enforce file hygiene |
| Checksum mismatch after extension edit | Changeset source or semantics changed | Keep changesets immutable; add new versions/migrations |
| Precondition runs slowly | Heavy query or external logic call | Move validation to a dedicated job |
| Rollback fails to restore data | Custom change had side effects or lacked an inverse | Design forward-fix/backup and document limits |
| Unknown which SQL ran | Custom logging lacks changeset identity | Attach deployment IDs and inspect DB history |
| Extension breaks after Liquibase upgrade | API/Java compatibility changed | Pin versions; run compatibility tests prior to upgrade |
| Customization works only locally | Relies on local files, env vars, or packages | Test from packaged artifacts |
| Many hidden changes in one changeset | Custom code does too much | Split changesets/jobs and clarify intent |
| One environment misses objects | Wrong `dbms`/context/label filters | Check `status` and schemas per environment |

When investigating, always collect the changelog artifact, extension version, generated SQL, logs, and `DATABASECHANGELOG`. Never edit history or disable preconditions before diagnosing root cause.

## 29. Practical Exercise: Simplifying an Over-Customized Migration

**Context:** A project has a custom change named `CreateCustomerTableHelper`. This extension merely creates the `customer` table, adds a primary key, and adds an `email` column. The changelog also uses environment-based `modifySql` and a precondition executing a full-table query.

### Part A — Assessment

1. Inspect the custom change contract and identify all side effects.
2. Check whether standard change types can replace it.
3. Inspect generated SQL per DBMS.
4. Determine whether the precondition genuinely needs a large data query.
5. Check whether `modifySql` can be removed or narrowed.
6. Verify how the extension is packaged in CLI and Spring Boot.

### Part B — Redesign

1. Use `createTable` for the table and columns.
2. Declare the primary key using standard attributes.
3. Use `tableExists`/`columnExists` preconditions when guarding assumptions.
4. Separate DBMS-specific SQL into changesets with `dbms` filters.
5. Move heavy data validation to a pre-migration job.
6. Keep historical changesets immutable; apply new changes via new changesets if already deployed.

### Part C — Testing

1. Run `validate`.
2. Generate `update-sql` per DBMS.
3. Run fresh installs on isolated databases.
4. Run upgrades from the prior release.
5. Verify schemas and data.
6. Test rollback or forward recovery.
7. Execute from packaged artifacts, not solely from the IDE.
8. Compare logs and `DATABASECHANGELOG`.

### Part D — Decision: Keep or Remove the Extension

Retain an extension only if remaining logic genuinely cannot be expressed clearly via change types, SQL, or separate jobs; has an owner; has tests; has version compatibility; and has operational docs. Otherwise, retire it cleanly via a controlled change in a new release.

### Self-Check Questions

- Why are standard change types usually easier to maintain than custom changes? **Because semantics are standardized, require less custom code, and are easier to review.**
- Is plain SQL always a bad choice? **No.** Concise, DBMS-scoped, well-tested SQL can be clearer than an extension.
- When should you use a `dbms` filter? **When an entire changeset targets only a specific DBMS.**
- Does `context` replace `dbms`? **No.** Context describes execution purpose/scope, whereas `dbms` selects the engine.
- Should preconditions scan huge datasets? **Not by default.** Use separate validation/jobs when checks are expensive.
- Why does `includeAll` require strict conventions? **Because adding files to the folder alters the set of loaded changesets.**
- What must a custom extension test? **Parsing, generated SQL, integration, rollback, failure handling, packaging, and compatibility.**
- Should you edit old changesets when replacing an extension implementation? **No.** Keep history immutable and add new migrations when needed.

## 30. Customization Limits Checklist

**Design**
- [ ] Evaluated standard change types before writing SQL/custom code.
- [ ] Each changeset has one clear purpose and narrow scope.
- [ ] Engine-specific SQL has a `dbms` filter and documented rationale.
- [ ] Contexts, labels, and preconditions are used for their intended purpose.
- [ ] `includeAll` uses controlled folders and naming conventions.
- [ ] Parameters are limited to necessary configuration with allowlists.
- [ ] No dependencies on wall-clock time, hostnames, user input, or external services.

**Custom Extensions**
- [ ] Genuine reusable use case exists.
- [ ] Accountable owner assigned.
- [ ] Inputs and side effects are clearly documented.
- [ ] Does not edit `DATABASECHANGELOG` or manage locks manually.
- [ ] Includes error handling and rollback/recovery.
- [ ] Covered by unit, parsing, generated SQL, and real-DBMS tests.
- [ ] Liquibase/Java/DBMS compatibility matrix documented.
- [ ] Extension is pinned, packaged, and promoted alongside artifacts.
- [ ] Both CLI and Spring Boot load the exact expected version.

**Testing and Operations**
- [ ] `validate`/`status`/`update-sql` run with production-matching config.
- [ ] Fresh install and upgrade tests exist.
- [ ] Rollback/forward-fix tests exist.
- [ ] Logs include deployment IDs and changeset identities.
- [ ] No secrets or sensitive data logged.
- [ ] Runbook covers missing or incompatible extensions.
- [ ] Plan exists for upgrading or retiring unneeded customizations.
- [ ] Deployed changesets remain immutable.

**Conclusion:** limiting customization keeps changelogs readable, reviewable, and reproducible. Prefer standard change types; use plain SQL or `modifySql` for narrow, tested differences; bound preconditions, contexts, labels, includes, and parameters; and build custom extensions only when clear reuse value, ownership, and a compatibility matrix exist. When every change has a small scope, verifiable SQL previews, honest rollbacks, and pinned artifacts, Liquibase scales to project needs without turning migrations into an opaque, brittle system.
