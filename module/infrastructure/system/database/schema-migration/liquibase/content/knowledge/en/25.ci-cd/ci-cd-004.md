# Reviewing, Approving, and Archiving Planned Deployment SQL

In the **CI/CD** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, planned deployment SQL is a critical input that lets reviewers see precisely how the database will change before a migration executes. A changelog declares intent; the `update-sql` command translates pending changesets into SQL based on the database state, DBMS, filters, and configuration at generation time. Reviewing, approving, and archiving that SQL helps teams catch hazardous operations, compare differences across environments, and preserve evidence tied to the release.

The scope of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on reviewing, approving, and archiving planned deployment SQL as a control gate in the release workflow.

Full focus of the module: mastering how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history, while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

The objective is that before approving, a reviewer can answer: which artifact produced this SQL, which database/DBMS is it targeting, which changesets will run, are there destructive operations or long locks, are execution conditions valid, and does the approved SQL still match the actual deployment run?

## 1. Distinguishing Changelogs, Planned SQL, and Executed SQL

These three artifacts serve distinct roles:

| Component | Meaning | Question It Answers |
|---|---|---|
| Changelog | Versioned description of changesets and change intent | What changes does the project request? |
| Planned SQL (`update-sql`) | SQL Liquibase generates for the current DB state/config | If update runs with these inputs, what SQL does Liquibase plan to send? |
| Executed SQL and history | Actual statements run and results recorded in the database/logs | What actually happened on the database? |

A changelog is not the final SQL. The same changeset can produce different SQL across DBMSs. Even on the same DBMS, it can produce different SQL if the database has a different changeset history, different contexts/labels, different parameters, or different precondition outcomes.

Planned SQL does not prove a migration has run. `update-sql` only generates a script for inspection; it applies no changes. After running `update`, you must still inspect logs, DATABASECHANGELOG, schema, and live data.

An approved SQL file also does not automatically guarantee a subsequent run will match it. If the artifact, configuration, filters, or database state changes, the SQL can diverge. Therefore, approvals must be bound to the exact artifact and deployment conditions.

## 2. Where Does SQL Preview Sit in the Pipeline?

A pipeline can be structured in the following order:

~~~text
Pull request
    |
Review changelog and changesets
    |
Build immutable artifact
    |
Validate + verify dependencies
    |
Select DBMS / environment / filters
    |
Liquibase status
    |
Liquibase update-sql
    |
Archive SQL preview + manifest
    |
Review SQL and assess risks
    |
Approval bound to artifact/preview
    |
Check freshness before deployment
    |
Liquibase update
    |
Reconcile history + schema + data
    |
Archive deployment evidence
~~~

Steps may be split across multiple jobs, provided a single release identifier flows end-to-end. The pipeline must generate a preview for each target DBMS and configuration; a PostgreSQL SQL file cannot represent MySQL or SQL Server SQL.

Do not automatically execute production migrations upon pull request merge if your process requires separate SQL review and approval. The preview must be generated, stored, and approved before granting production execution authority.

## 3. Capturing Full Inputs Before Generating SQL

An SQL preview is meaningful only when its exact inputs are known. A minimal manifest should record:

- Repository, commit SHA, and artifact digest.
- Changelog/master changelog version.
- Liquibase, Java, JDBC driver, and extension versions.
- DBMS and engine version.
- Database alias, target schema, and default schema.
- Contexts, label filters, and DBMS filters.
- Non-sensitive changelog parameters.
- Transaction- or command-related options.
- Preview generation timestamp.
- DATABASECHANGELOG state at preview time.
- Deployment ID and job attempt.

Illustrative manifest example:

~~~yaml
deployment:
  id: deploy-20261119-1842
  environment: staging
  release: customer-service-4.8.0
  commit: a1b2c3d
  artifactDigest: sha256:example-digest
database:
  target: customer-service-staging
  dbms: postgresql
  version: "16"
  defaultSchema: app
liquibase:
  version: "pinned-version"
  changeLog: db/changelog/db.changelog-master.yaml
  contexts: staging
  labels: release-4.8
  parameters:
    appSchema: app
preview:
  command: update-sql
  generatedAt: "2026-11-19T10:42:31Z"
~~~

The values above are examples only, not default settings. Never place passwords, tokens, or credential-bearing JDBC URLs in a manifest. If database or schema names are considered sensitive, use an alias classified per organizational policy.

Never record a vague label like "production" without DBMS/version if the system supports multiple engines. Reviewers must know exactly which target the SQL was generated for.

## 4. Checking the Changelog Before Generating SQL

Before previewing, verify:
- The master changelog points to the right entry point.
- All included files exist in the artifact.
- No unintended draft or backup files are included.
- ID/AUTHOR/FILENAME values are stable.
- Previously deployed changesets have not been altered.
- Checksums match DATABASECHANGELOG.
- Context/label/dbms filters are accurate.
- Parameters are allowlisted and validated.
- Preconditions are meaningful and not used to mask errors.
- Rollbacks are declared or irreversible limits are documented.

You can run:

~~~bash
liquibase validate
liquibase status --verbose
~~~

`validate` checks changelog issues detectable by your Liquibase version. `status --verbose` shows which changesets are pending for the current database and filters. Results depend on version, configuration, and DB state.

A passing `validate` does not prove runtime SQL will succeed. It does not replace reviewing generated SQL, checking database privileges, testing data, or verifying locking behavior.

If `status` omits an expected changeset, halt the preview workflow and inspect master includes, contexts/labels, DBMS filters, logical paths, and target database. Never approve an SQL file missing expected changesets merely because the command exited 0.

## 5. Generating SQL with update-sql

Once inputs are confirmed, generate the planned SQL:

~~~bash
liquibase update-sql
~~~

In the CLI, the changelog, URL, driver, credentials, contexts, labels, and parameters can be passed via properties or command options. Use the exact syntax for your pinned version.

Example run with explicit configuration:

~~~bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url=jdbc:postgresql://db.example.internal:5432/customer_service \
  --username=migration_user \
  --driver=org.postgresql.Driver \
  --context-filter=staging \
  update-sql
~~~

This is a CLI example; pass passwords via a secret provider or secure runner mechanism, never on the command line where process lists or logs could expose them. Context/label option names vary across Liquibase versions; check `liquibase help` and version-specific docs.

You can redirect output into a pipeline artifact file, for example:

~~~bash
liquibase update-sql > update-preview.sql
~~~

Ensure the runner captures both stdout and stderr, preserves the command's exit code, and does not swallow error messages during redirection. If the command fails, never treat a partial output file as a complete preview eligible for approval.

The SQL preview must be generated from the exact artifact and configuration that will be used for update. Never edit the generated SQL file afterward to "clean it up" without keeping the original; if reviewer annotations are needed, place them in a separate review record.

## 6. Generating Separate Previews per DBMS and Environment

The same changelog may target PostgreSQL, MySQL, SQL Server, or Oracle. However:
- Type mappings can differ.
- Identity/sequence mechanisms can differ.
- Online/concurrent index creation syntax differs.
- Transactional DDL behavior differs.
- Identifier quoting and length limits differ.
- Engine-specific SQL is chosen via `dbms` filters.
- Precondition metadata queries can yield different results.
- Default schemas and search paths differ.

Therefore, generate a preview for each supported target combination.

| Target | Preview Artifact | What Reviewer Must Confirm |
|---|---|---|
| PostgreSQL staging | PostgreSQL SQL + manifest | Schema, indexes, sequences, locks |
| PostgreSQL production | Production SQL + manifest | Accurate filters and database state |
| MySQL staging | MySQL SQL + manifest | Type mapping, indexes, engine behavior |
| SQL Server production | SQL Server SQL + manifest | Schema, identity, transactions/locks |
| Oracle production | Oracle SQL + manifest | Sequences, identifiers, DDL behavior |

This is a sample matrix; include only DBMS/versions actually covered by your support policy.

Never reuse a staging SQL preview for production if history state, parameters, or DBMS target differ. Even on the same engine, previews can differ if production already contains different changesets or objects than staging.

## 7. Reviewing SQL Structure and Execution Order

Reviewers must read the entire SQL output in execution order, not just scan for CREATE TABLE statements.

Check:
1. Are schemas or foundational objects created before use?
2. Are parent tables created before foreign keys?
3. Are columns created before constraints or indexes?
4. Is seed data inserted before steps that reference it?
5. Do backfills run before NOT NULL or UNIQUE constraints are added?
6. Are views/routines created after their dependencies?
7. Do drops or renames occur only after consumers have migrated?
8. Is DBMS-specific SQL accidentally targeted at the wrong engine?
9. Are any statements outside the release scope?
10. Are there unexpected metadata or privilege changes?

Example sound ordering:

~~~text
CREATE SCHEMA (if needed and authorized)
CREATE TABLE reference
CREATE TABLE customer
ADD PRIMARY KEY / FOREIGN KEY
INSERT reference data
ADD nullable column
BACKFILL data
VALIDATE data
ADD NOT NULL / UNIQUE
CREATE INDEX
CREATE OR REPLACE VIEW
~~~

This is an illustrative order; actual dependencies may vary. Not every index belongs at the end, and some indexes may require dedicated online creation strategies.

If the SQL preview contains statements unrelated to the pull request changes, halt approval and investigate: `includeAll` picking up unintended files, wrong parameters, divergent database history, or an artifact built from the wrong commit.

## 8. Identifying Destructive or Hard-to-Reverse Statements

Statements requiring heightened scrutiny:
- DROP TABLE, DROP COLUMN.
- TRUNCATE.
- Unbounded DELETE statements or overly broad WHERE clauses.
- Full-table UPDATE statements.
- ALTER COLUMN changing type/length with data truncation risk.
- SET NOT NULL while NULL rows still exist.
- Adding UNIQUE while duplicates exist.
- Modifying primary or foreign keys.
- Changing schemas, owners, or grants.
- Rebuilding indexes or table-locking operations.
- Altering partitions, sequences, or identity columns.

For each statement, reviewers should ask:
- Which rows or objects are affected?
- Is any data deleted or irreversibly transformed?
- Is a backup or snapshot required?
- Can the operation be batched?
- Does it cause long locks or downtime?
- Will older application versions remain compatible?
- Does rollback actually restore data, or only structure?
- Is there a forward-fix plan if rollback is unsafe?

Never approve DROP/DELETE operations based solely on a changeset name or comment. Understand the predicates and live data.

## 9. Reviewing Locks, Transactions, and Runtime Duration

Valid SQL can still cause operational outages due to locks or execution duration.

Check:
- Does the DDL lock the table?
- Can indexes be built online/concurrently?
- Does the engine support transactional DDL for that statement?
- Does a single changeset bundle too many operations?
- Do UPDATE/DELETE statements perform full table scans?
- Do indexes support the WHERE predicates?
- Are batch sizes and transaction durations appropriate?
- How much could replication lag, WAL/redo, or transaction logs grow?
- Are pipeline, connection, and database timeouts sufficient?
- Can the operation be paused or resumed?

A migration that finishes instantaneously on an empty test database can run for hours in production. Previews show the statements, whereas actual execution plans and runtimes require testing against representative data or an equivalent environment.

For high-risk changes, require a DBA or database owner review and confirm the maintenance window or online strategy before approval.

## 10. Reviewing Data and Precondition Logic

Compare the SQL preview against preconditions in the changelog. Example:

~~~yaml
preConditions:
  - onFail: HALT
  - sqlCheck:
      expectedResult: "0"
      sql: |
        SELECT COUNT(*)
        FROM app.customer
        WHERE email IS NULL
~~~

Reviewers need to know:
- Which database evaluates the precondition.
- Whether it runs at changelog level or changeset level.
- What `onFail`/`onError` behavior is configured.
- On failure, does Liquibase halt, warn, or mark the changeset ran?
- Is the precondition query expensive?
- Could the query outcome change between preview and execution?

Preconditions are not always fully represented in generated SQL output. Some checks are evaluated by Liquibase prior to executing the change. Therefore, reviewers must read both the changelog and the SQL preview.

Never treat `update-sql` as proof that all preconditions will pass during a later `update`. The database can change between runs. For critical invariants, re-verify close to execution and ensure concurrent writers cannot violate the invariant between check and change.

Never use `MARK_RAN` to sweep an unmet condition under the rug.

## 11. Reviewing Parameter Substitution and Filters

Contexts, labels, DBMS filters, and changelog parameters shape the generated SQL set.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-010-create-audit"
      author: "team-db"
      dbms: postgresql
      contextFilter: production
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

Reviewers must verify:
- Does the DBMS filter match the target?
- Do contexts/labels select the right changesets?
- Is the schema parameter on an allowlist?
- Are any parameters empty or sourced from untrusted inputs?
- Does the preview use the exact same values as execution?
- Does any profile configuration accidentally exclude a required migration?

Do not rely solely on a profile name as proof of the target database. Check URL/alias, DBMS metadata, and effective filters. Never put secrets into parameters or manifests.

## 12. Reviewing Rollback SQL Separately

When changesets define rollbacks, generate rollback SQL for inspection whenever the workflow requires recoverability assessment:

~~~bash
liquibase rollback-sql --tag=release-before-change
~~~

Option names and rollback target selection depend on your Liquibase version. Verify that the tag exists, sits at the intended milestone, and scopes the rollback accurately.

Rollback SQL must be reviewed independently:
- Does it drop data?
- Does it destroy data written after the migration?
- Does it accurately restore prior values?
- Were dependent objects created after the changeset?
- Can rollback run while the newer application version is still serving traffic?
- Does it involve non-transactional DDL?
- Is backup/restore required instead of rollback logic?

Rollback SQL is merely a generated undo plan; it does not prove rollback is safe in production. A changeset with a `dropColumn` rollback will destroy all data written to the new column.

For irreversible changes, document the forward-fix or restore plan explicitly. Never declare dummy rollbacks just to satisfy a pipeline file check.

## 13. SQL Review Checklist by Change Type

| Category | Inspection Points |
|---|---|
| CREATE TABLE | Schema, types, nullability, PK, defaults, owner |
| ADD COLUMN | Nullable/default, backfill, compatibility |
| DROP/RENAME | Legacy consumers, data loss, multi-phase rollout |
| ALTER TYPE | Casts, truncation, precision, locks |
| FOREIGN KEY | Orphan rows, validation, supporting indexes |
| UNIQUE | Duplicates, collation, NULL semantics |
| INDEX | Table size, online strategy, locks, query benefit |
| UPDATE/DELETE | WHERE predicates, row count, batching, transactions |
| SEED | Idempotency, unique keys, environment scope, sensitive data |
| VIEW/ROUTINE | Dependencies, privileges, DBMS syntax |
| GRANT/REVOKE | Principals, scope, and least privilege |
| DROP/TRUNCATE | Backups, elevated approval, recovery |

Reviewers must confirm more than valid SQL syntax. They must confirm the change matches business intent, targets the right environment, and aligns with the deployment strategy.

## 14. Approval Workflow and Separation of Duties

An approval workflow should separate:
- Changeset author.
- Technical reviewer.
- DBA/database owner for high-risk changes.
- Production approver.
- Service identity executing the migration.
- Post-deployment verifier.

Approvals should bind to:
- Deployment ID.
- Commit SHA.
- Artifact digest.
- SQL preview digest.
- DBMS/version and target alias.
- Contexts/labels/parameters.
- Approver identity and timestamp.
- Authorized execution scope.

Never use one blanket approval for every database or SQL variant. A PostgreSQL staging preview does not approve Oracle production SQL. If SQL or manifest contents change after approval, invalidate the prior approval and re-run review.

For destructive operations, privilege changes, or downtime-risk migrations, require reviewers/approvers with matching expertise and authority. Do not allow authors to self-approve every gate when policy mandates independent oversight.

## 15. Binding Approval to an Immutable Artifact

The SQL preview must be tied to the built changelog artifact. One approach:
1. Build the changelog artifact from the reviewed commit.
2. Compute the artifact digest.
3. Generate the SQL preview from that artifact.
4. Compute digests of the SQL file and manifest.
5. Archive all three artifacts together.
6. Bind approvals to those digests.
7. Have the deployment job re-verify digests before executing.

Example manifest:

~~~yaml
approval:
  deploymentId: deploy-20261119-1842
  artifactDigest: sha256:artifact-digest
  sqlDigest: sha256:sql-preview-digest
  manifestDigest: sha256:manifest-digest
  target: customer-service-prod
  dbms: postgresql
  reviewer: database-reviewer
  approvedAt: "2026-11-19T11:00:00Z"
  decision: approved
~~~

The digests shown are placeholders, not real values. Use SHA-256 or your organization's integrity/signing standard. Never recompute a checksum from a different file after approval without updating the approval record.

Immutable artifacts prove reviewers inspected the exact payload being deployed. If the pipeline rebuilds the changelog from a changed branch, require a fresh preview and fresh approval.

## 16. Where and How to Archive SQL Previews

An SQL preview is a deployment artifact. Store it in an artifact repository or CI/CD storage system offering:
- Clear read/write/delete access controls.
- Versioning or immutable retention where required.
- Encryption in transit and at rest.
- Access auditing.
- Retention aligned with environment and compliance policy.
- Linkage to jobs, commits, approvals, and deployment records.

Example artifact folder structure:

~~~text
migration-review/
  customer-service/
    4.8.0/
      deploy-20261119-1842/
        manifest.yaml
        update-preview.sql
        rollback-preview.sql
        validate.log
        status.log
        review-record.md
        checksums.txt
~~~

This structure is illustrative. Never keep artifacts solely inside a temporary runner workspace or ephemeral filesystem. When a job or pod terminates, the evidence must persist in managed storage.

Filenames should include target/DBMS, or the manifest must specify the target unambiguously. Avoid generic names like `update.sql` when multiple environments share a bucket.

Never store credentials inside SQL previews or manifests. Restrict read access to SQL previews because they expose table names, columns, business logic, and internal structure.

## 17. Securing SQL Previews and Manifests

An SQL preview may expose:
- Internal schema/table/column names.
- Literals in INSERT/UPDATE statements.
- Seed data.
- Business logic inside views and routines.
- User/role names and grants.
- Paths or environment metadata.

Controls:
- Never publish artifacts publicly.
- Redact secrets and personal data if present.
- Scope viewer access by environment.
- Never paste raw files into unauthorized chat channels or tickets.
- Audit downloads and deletions.
- Never pass passwords via command options captured in logs.
- Use secret stores for database connections.
- Maintain dedicated retention rules for previews and debug outputs.

Redaction requires care: editing an SQL preview after generation breaks parity with the original SQL produced by Liquibase. If a redacted copy must be shared more broadly, keep the unmodified original in restricted storage and store the redacted copy separately with clear linkage; never execute the redacted copy.

## 18. Freshness: When Does a Preview Become Stale?

An SQL preview reflects database state and configuration at generation time. It becomes stale when:
- Another migration runs after the preview.
- A DBA modifies schema directly.
- DATABASECHANGELOG changes.
- Another job creates or drops objects.
- Contexts, labels, or parameters change.
- The artifact or extensions are updated.
- The DBMS is upgraded.
- A precondition changes outcome because data changed.

Before deployment:
1. Verify the artifact digest still matches the approved build.
2. Verify target alias and DBMS/version.
3. Verify contexts, labels, and parameters.
4. Re-run `status` to inspect pending changesets.
5. Verify no other migration job is concurrently updating the database.
6. Check for schema/history changes since preview generation.
7. If state changed, generate a fresh preview and re-review.

For rapidly changing environments, keep preview validity windows short and explicit. Never approve an old SQL file and execute `update` days later without re-checking database state.

## 19. Avoid Arbitrary Manual Execution of Preview SQL

By default, once the SQL preview is reviewed, the pipeline should execute the migration via Liquibase `update` using the exact approved artifact and configuration. Liquibase manages changeset execution and records history accordingly.

If you take the `update-sql` file and run it manually with an external SQL client:
- The database changes while DATABASECHANGELOG may not be updated as Liquibase expects.
- The next Liquibase `update` may attempt to re-run changesets.
- Checksums and history may diverge from actual actions.
- Transaction boundaries and lock handling can differ.
- Auxiliary Liquibase metadata statements may not be managed cleanly.

Use an external SQL execution path only if the organization has an explicit design for synchronizing history and locks, tested it on the target DBMS, obtained special approval, and documented a reconciliation runbook. Never assume running an SQL file in `psql`, `sqlcmd`, or an SQL client is automatically equivalent to Liquibase `update`.

Reviewing preview SQL does not mean manually running the preview file. The preview is evidence for approval; the execution path must be governed separately.

## 20. Ensuring Preview and Execution Use Identical Configuration

A frequent source of drift is generating previews with one configuration and executing with another:

| Component | Preview | Execution Must Match |
|---|---|---|
| Changelog artifact | Digest A | Digest A |
| Liquibase version | Version X | Version X |
| JDBC driver | Version Y | Version Y |
| DBMS/target | PostgreSQL staging | Same approved target |
| Context | staging | Identical filter |
| Label | release-4.8 | Identical filter |
| Parameters | appSchema=app | Identical values |
| Changelog path | Master A | Master A |
| Extensions | Version E | Version E |

If the organization intentionally promotes the same changelog artifact across target environments, generate a dedicated preview per target. A staging preview cannot serve as approval for production when production data/history differ.

Configuration should come from an immutable manifest or versioned deployment definition. Never let the preview job and execution job read two unverified sets of environment variables.

## 21. Detecting Changes Between Preview and Execution

Right before `update`, the pipeline can re-run:
- `validate`.
- `status --verbose`.
- Artifact digest verification.
- DBMS metadata verification.
- Migration lock and runner ownership checks.
- Critical precondition checks via appropriate mechanisms.

If pending changesets differ from the approved preview, halt deployment. Generate new SQL and require re-review when changes affect approved content.

Avoid naive string comparison across entire SQL files if outputs contain unstable timestamps or comments; define canonicalization or compare digests per archived artifact. Never ignore differences in executable statements merely because metadata differs.

Approvals must expire whenever SQL content, artifacts, or critical configuration change.

## 22. Testing Preview Determinism Across Multiple Runs

One stability check is generating the preview twice against the exact same database state and configuration in an isolated test environment.

Goals:
- Identical artifact and DB state produce equivalent SQL sets.
- No timestamps or random values alter SQL semantics.
- Contexts and labels select identical changesets.
- Parameter substitution yields identical results.
- No dependency on local files or hostnames.
- Extensions produce deterministic output.

Output lines need not match byte-for-byte if headers, comments, or generation timestamps appear. Compare the actual SQL statements and changeset scope. If meaningful differences emerge, investigate before submitting for approval.

Determinism is particularly important when changelogs use custom extensions, dynamic SQL, or `includeAll`.

## 23. Reviewing Generated SQL in Pull Requests

A practical pattern is attaching previews to pull requests or internal review portals, accompanied by:
- Summary of new changesets.
- SQL preview per target DBMS.
- Link to changelog source.
- Fresh install and upgrade test results.
- Rollback test results or documented limitations.
- Lock/downtime risk assessment.
- Estimated affected row counts if applicable.
- Required approvers.

Reviewers should inspect both the changelog and the SQL. The changelog explains intent; SQL reveals the concrete statements generated. If generated SQL fails to reflect intent, never edit the SQL preview file to hide the discrepancy; fix the changelog/configuration and regenerate.

For simple changes, review may live inside the pull request. For production or high-risk changes, require a separate deployment approval after generating the preview against the target environment.

## 24. Automating Policy Checks Before Approval

Pipelines can scan for risky patterns:
- DROP TABLE / DROP COLUMN.
- TRUNCATE.
- DELETE/UPDATE lacking WHERE clauses.
- ALTER COLUMN capable of truncating data.
- Overly broad GRANT privileges.
- Engine-specific SQL lacking a `dbms` filter.
- Changesets missing rollbacks where policy requires them.
- `includeAll` pointing to directories with unexpected files.
- Non-allowlisted parameters.
- Extensions outside the approved version allowlist.
- Preview target mismatched with environment.

Automated policy checks are only a filter. They can raise false positives or miss dynamic SQL, stored procedures, and specialized syntax. They never replace expert human review.

Example pipeline logic:

~~~text
if validate failed:
    stop
if artifact digest differs from reviewed build:
    stop
if target DBMS is unsupported:
    stop
if generated SQL contains destructive change:
    require elevated approval
if preview or manifest changed after approval:
    invalidate approval
if status differs from reviewed pending set:
    regenerate preview and review
otherwise:
    allow migration job
~~~

Conditions must be enforced using live pipeline data. Never print a warning and still permit production deployment when policy mandates blocking.

## 25. Archiving Rollback Previews and Recovery Plans

Beyond forward SQL, evaluate rollback or forward-fix plans:

- Can rollback SQL be generated for the chosen tag/count/date?
- Do changesets declare explicit rollbacks?
- Would rollback delete newly written data?
- Is non-transactional DDL involved?
- Is the previous application version compatible with the rolled-back schema?
- Is backup restoration required?
- Is a forward fix safer?

Archive rollback previews when policy requires, tagging them clearly with target, tag/rollback scope, and generation timestamp. A `rollback-sql` file generated for a different tag cannot serve as the recovery plan for the current release.

Never execute an archived rollback preview in production simply because the file was once approved. Database state after an incident may differ from preview time; always inspect history and schema and build an appropriate recovery plan.

## 26. Recording Approval After SQL Is Archived

The approval record should capture:
- SQL reviewer.
- Approver.
- Timestamp.
- Deployment ID.
- Artifact digest.
- SQL preview digest.
- Manifest digest.
- Target DBMS/version/database alias.
- Contexts/labels/parameters.
- Assessed risks.
- Deployment conditions and maintenance window.
- Rollback/forward-recovery decision.

If a reviewer only clicks approve on a changelog in a pull request without seeing the target SQL preview, do not count that as production SQL approval when policy requires SQL inspection.

Never carry an approval over to another deployment by copying status. Approvals are bound to a specific artifact and target.

## 27. Archiving and Retrieving Evidence

A deployment evidence bundle can include:

~~~text
deployment-id/
  manifest.yaml
  artifact-digest.txt
  update-preview.sql
  rollback-preview.sql
  validate.log
  status.log
  review-record.json
  approval-record.json
  test-results/
  execution.log
  post-deployment-checks.json
~~~

Not every deployment requires every file listed above. Select an evidence set proportional to risk and audit needs.

Store evidence in an artifact store or CI/CD system providing:
- Versioning.
- Separated read/write/delete permissions.
- Encryption.
- Download and deletion auditing.
- Retention policies.
- Linkage between commits and deployments.
- Storage independent of the target database.

Never leave SQL files solely in a runner workspace or temporary build directory. Once a runner is destroyed, evidence must remain intact in managed storage.

## 28. Securing SQL Previews

SQL can expose data structures and internal design. When containing literals, it can expose seed or business data.

Practices:
- Never write credentials into SQL or command lines.
- Avoid real personal data in preview seeds unless strictly necessary.
- Redact secrets before sharing.
- Restrict read access to production artifacts.
- Never commit SQL previews into public repositories.
- Encrypt at rest and in transit.
- Audit access.
- Enforce policy-based retention.
- Keep the unmodified original immutable if a redacted copy is created for broader review.

If redaction alters SQL, the redacted version is strictly for human viewing; never execute it. Maintain a clear link to the restricted original.

## 29. Investigating When Actual SQL Differs from Preview

If actual deployment SQL or changesets diverge from the approved version:
1. Stop the job if still running and safe to halt.
2. Record deployment ID, command, artifact digest, and target.
3. Preserve stdout/stderr and database logs.
4. Compare the live manifest against the approved preview.
5. Check Liquibase, driver, and extension versions.
6. Check contexts, labels, DBMS filters, and parameters.
7. Inspect DATABASECHANGELOG and database state at runtime.
8. Check whether another migration ran concurrently or in between.
9. Assess how far schema/data changed.
10. Proceed only after the owner decides on reconciliation, rollback, or forward fix.

Never edit an old SQL preview to make it look like the executed SQL. Preserve both versions and document the discrepancy.

## 30. Handling Common Review Scenarios

| Scenario | Action |
|---|---|
| SQL preview contains DROP COLUMN | Require consumer analysis, data check, backup, and elevated approval |
| Preview misses expected changesets | Inspect includes, filters, history, and target |
| Preview contains SQL for wrong DBMS | Halt, inspect `dbms` filter and configuration |
| `update-sql` fails | Never approve partial output; investigate root cause |
| SQL changed after approval | Invalidate prior approval, regenerate, and re-review |
| DB history changed after preview | Re-run `status` and generate a fresh preview |
| Artifact digest differs | Do not deploy unapproved artifacts |
| Parameter changed | Regenerate SQL, manifest, and approval |
| SQL exposes secrets/PII | Quarantine artifact, redact, and follow incident policy |
| No rollback SQL available | Assess forward fix/restore and document limitations |
| Preview matches but execution fails | Inspect DB locks, privileges, data, transactions, and server logs |
| One DBMS lacks a preview | Release is not cleared for that engine |

## 31. Hands-On Exercise: Reviewing and Approving Planned Deployment SQL

**Scenario:** A release adds a `status_code` column to `customer`, backfills existing rows, and creates an index. The system supports PostgreSQL and MySQL; production requires approval prior to migration.

### Part A — Prepare the Artifact

1. Author changesets in a reviewed branch.
2. Build an immutable changelog artifact.
3. Record the commit SHA and artifact digest.
4. Pin Liquibase, drivers, and extensions.
5. Define target DBMS/versions, schemas, contexts/labels, and parameters.

### Part B — Generate Previews

1. Run `validate`.
2. Run `status --verbose`.
3. Confirm the pending changeset set.
4. Run `update-sql` against PostgreSQL staging.
5. Archive `update-preview-postgresql.sql` and its manifest.
6. Run again against MySQL staging.
7. Archive `update-preview-mysql.sql` and its separate manifest.
8. Check exit codes and never approve partial output files.

### Part C — Review

1. Cross-check each SQL statement against the changelog.
2. Verify schemas and dependency ordering.
3. Verify the backfill UPDATE and WHERE clauses.
4. Assess lock/time estimates and index creation strategy.
5. Verify preconditions, contexts, labels, and `dbms` filters.
6. Review rollback or forward-recovery plan.
7. Run tests against a database with representative data.
8. Document risks and obtain required approvals.

### Part D — Approval and Execution

1. Compute digests for the SQL preview and manifest.
2. Bind approval to the specific artifact, preview, and target.
3. Before deployment, re-verify the artifact digest and database status.
4. If state or preview changed, halt and re-review.
5. Run Liquibase `update` using the exact approved artifact and config.
6. Archive execution logs and exit code.
7. Reconcile DATABASECHANGELOG, schema, and data.
8. Archive the deployment evidence bundle.

### Self-Check Questions

- Does `update-sql` execute the migration? **No.** It generates planned SQL.
- Can a staging preview be reused for production? **No, if target state or configuration differs.** Production requires its own preview.
- Why must approvals bind to digests? **To ensure reviewers approved the exact artifact and SQL being deployed.**
- Does an SQL preview replace the changelog? **No.** The changelog is the versioned source of truth describing changes; the preview is SQL generated from a specific state.
- What if the database changes after preview generation? **Check status and generate a fresh preview; prior approval may no longer be valid.**
- Should you manually run the SQL file via a client after review? **Not by default.** Let Liquibase `update` manage execution and history.
- Why review rollback separately? **Because rollbacks can delete data or fail to reverse changes completely.**
- If `update-sql` fails yet produces a non-empty file, can it be approved? **No.** Partial output is not a valid preview.

## 32. Checklist for Reviewing, Approving, and Archiving SQL

**Inputs and Reproducibility**
- [ ] Changelog artifact is built and has a digest.
- [ ] Commit SHA, Liquibase, Java, JDBC driver, and extensions are recorded.
- [ ] DBMS/version, target alias, and schema are explicit.
- [ ] Contexts, labels, DBMS filters, and parameters are recorded.
- [ ] Master changelog and all includes exist inside the artifact.
- [ ] Historical changesets are immutable and checksums verified.

**SQL Generation**
- [ ] `validate` passes.
- [ ] `status --verbose` reports the expected pending changesets.
- [ ] `update-sql` succeeds with the exact target and config.
- [ ] Separate SQL previews exist for each required DBMS/environment.
- [ ] Exit code is recorded; partial output is never treated as success.
- [ ] Preview includes timestamp and deployment ID.

**Technical Review**
- [ ] SQL matches the changelog and business intent.
- [ ] Dependency order is valid.
- [ ] Risky DROP/DELETE/TRUNCATE/ALTER statements have been evaluated.
- [ ] Preconditions, filters, and parameters are accurate.
- [ ] Locks, transactions, runtime duration, and online strategies are evaluated.
- [ ] Data, backfills, and constraints are verified.
- [ ] Rollback or forward recovery is reviewed independently.
- [ ] SQL contains no secrets or out-of-scope sensitive data.

**Approval and Freshness**
- [ ] Approval is bound to artifact digest, SQL digest, and manifest digest.
- [ ] Reviewers and approvers hold the proper roles.
- [ ] Target DBMS/environment matches the approval.
- [ ] Before execution, artifact and database status were re-verified.
- [ ] If SQL, config, or state changed, old approval is invalidated and re-reviewed.

**Archiving and Execution**
- [ ] SQL preview and manifest are stored in a controlled artifact store.
- [ ] Encryption, access auditing, and retention are enforced.
- [ ] Artifacts are not kept solely in temporary workspaces.
- [ ] Execution uses the exact approved artifact and configuration.
- [ ] Liquibase `update` manages execution and history per workflow.
- [ ] Logs, exit codes, and post-deployment checks exist.
- [ ] DATABASECHANGELOG, schema, and data are reconciled.
- [ ] Deployment evidence bundle remains retrievable after the job finishes.

**Conclusion:** Reviewing and approving planned deployment SQL is the control gate linking changelogs to actual database operations. `update-sql` shows reviewers the exact statements generated for the active DBMS, history, and filters; manifests and digests uniquely identify the artifact and target; approvals capture accountability; and freshness checks ensure database state has not invalidated the preview. Archiving SQL alongside logs, history, and verification checks in a controlled artifact store gives the organization full traceability for every migration. Keeping execution under Liquibase management with the exact approved artifact and configuration preserves changeset history while maintaining complete evidence for review, auditing, and investigation.
